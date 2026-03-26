import asyncio
import io
import os
import tarfile
import tempfile
import uuid
from typing import Dict, Optional

import docker
from docker.errors import NotFound
from docker.models.containers import Container

from modules.orchestration.runtime.sandbox.core.exceptions import SandboxTimeoutError
from modules.orchestration.runtime.sandbox.core.terminal import AsyncDockerizedTerminal
from shared.config.backend_config import SandboxSettings


class DockerSandbox:
    def __init__(
        self,
        config: Optional[SandboxSettings] = None,
        volume_bindings: Optional[Dict[str, str]] = None,
    ):
        self.config = config or SandboxSettings()
        self.volume_bindings = volume_bindings or {}
        self.client = docker.from_env()
        self.container: Optional[Container] = None
        self.terminal: Optional[AsyncDockerizedTerminal] = None

    async def create(self) -> "DockerSandbox":
        try:
            host_config = self.client.api.create_host_config(
                mem_limit=self.config.memory_limit,
                cpu_period=100000,
                cpu_quota=int(100000 * self.config.cpu_limit),
                network_mode="none" if not self.config.network_enabled else "bridge",
                binds=self._prepare_volume_bindings(),
            )
            container_name = f"sandbox_{uuid.uuid4().hex[:8]}"
            container = await asyncio.to_thread(
                self.client.api.create_container,
                image=self.config.image,
                command="tail -f /dev/null",
                hostname="sandbox",
                working_dir=self.config.work_dir,
                host_config=host_config,
                name=container_name,
                tty=True,
                detach=True,
            )
            self.container = self.client.containers.get(container["Id"])
            await asyncio.to_thread(self.container.start)
            self.terminal = AsyncDockerizedTerminal(
                container["Id"],
                self.config.work_dir,
                env_vars={"PYTHONUNBUFFERED": "1"},
            )
            await self.terminal.init()
            return self
        except Exception as e:
            await self.cleanup()
            raise RuntimeError(f"Failed to create sandbox: {e}") from e

    def _prepare_volume_bindings(self) -> Dict[str, Dict[str, str]]:
        bindings = {}
        work_dir = self._ensure_host_dir(self.config.work_dir)
        bindings[work_dir] = {"bind": self.config.work_dir, "mode": "rw"}
        for host_path, container_path in self.volume_bindings.items():
            bindings[host_path] = {"bind": container_path, "mode": "rw"}
        return bindings

    @staticmethod
    def _ensure_host_dir(path: str) -> str:
        host_path = os.path.join(
            tempfile.gettempdir(),
            f"sandbox_{os.path.basename(path)}_{os.urandom(4).hex()}",
        )
        os.makedirs(host_path, exist_ok=True)
        return host_path

    async def run_command(self, cmd: str, timeout: Optional[int] = None) -> str:
        if not self.terminal:
            raise RuntimeError("Sandbox not initialized")
        try:
            return await self.terminal.run_command(
                cmd, timeout=timeout or self.config.timeout
            )
        except TimeoutError as exc:
            raise SandboxTimeoutError(
                f"Command execution timed out after {timeout or self.config.timeout} seconds"
            ) from exc

    async def read_file(self, path: str) -> str:
        if not self.container:
            raise RuntimeError("Sandbox not initialized")
        try:
            resolved_path = self._safe_resolve_path(path)
            tar_stream, _ = await asyncio.to_thread(
                self.container.get_archive, resolved_path
            )
            content = await self._read_from_tar(tar_stream)
            return content.decode("utf-8")
        except NotFound as exc:
            raise FileNotFoundError(f"File not found: {path}") from exc
        except Exception as e:
            raise RuntimeError(f"Failed to read file: {e}") from e

    async def write_file(self, path: str, content: str) -> None:
        if not self.container:
            raise RuntimeError("Sandbox not initialized")
        try:
            resolved_path = self._safe_resolve_path(path)
            parent_dir = os.path.dirname(resolved_path)
            if parent_dir:
                await self.run_command(f"mkdir -p {parent_dir}")
            tar_stream = await self._create_tar_stream(
                os.path.basename(path), content.encode("utf-8")
            )
            await asyncio.to_thread(
                self.container.put_archive, parent_dir or "/", tar_stream
            )
        except Exception as e:
            raise RuntimeError(f"Failed to write file: {e}") from e

    def _safe_resolve_path(self, path: str) -> str:
        if ".." in path.split("/"):
            raise ValueError("Path contains potentially unsafe patterns")
        return os.path.join(self.config.work_dir, path) if not os.path.isabs(path) else path

    async def copy_from(self, src_path: str, dst_path: str) -> None:
        try:
            parent_dir = os.path.dirname(dst_path)
            if parent_dir:
                os.makedirs(parent_dir, exist_ok=True)
            resolved_src = self._safe_resolve_path(src_path)
            stream, _ = await asyncio.to_thread(self.container.get_archive, resolved_src)
            with tempfile.TemporaryDirectory() as tmp_dir:
                tar_path = os.path.join(tmp_dir, "temp.tar")
                with open(tar_path, "wb") as f:
                    for chunk in stream:
                        f.write(chunk)
                with tarfile.open(tar_path) as tar:
                    members = tar.getmembers()
                    if not members:
                        raise FileNotFoundError(f"Source file is empty: {src_path}")
                    if os.path.isdir(dst_path):
                        tar.extractall(dst_path)
                    else:
                        if len(members) > 1:
                            raise RuntimeError(
                                f"Source path is a directory but destination is a file: {src_path}"
                            )
                        with open(dst_path, "wb") as dst:
                            src_file = tar.extractfile(members[0])
                            if src_file is None:
                                raise RuntimeError(f"Failed to extract file: {src_path}")
                            dst.write(src_file.read())
        except docker.errors.NotFound as exc:
            raise FileNotFoundError(f"Source file not found: {src_path}") from exc
        except Exception as e:
            raise RuntimeError(f"Failed to copy file: {e}") from e

    async def copy_to(self, src_path: str, dst_path: str) -> None:
        try:
            if not os.path.exists(src_path):
                raise FileNotFoundError(f"Source file not found: {src_path}")
            resolved_dst = self._safe_resolve_path(dst_path)
            container_dir = os.path.dirname(resolved_dst)
            if container_dir:
                await self.run_command(f"mkdir -p {container_dir}")
            with tempfile.TemporaryDirectory() as tmp_dir:
                tar_path = os.path.join(tmp_dir, "temp.tar")
                with tarfile.open(tar_path, "w") as tar:
                    if os.path.isdir(src_path):
                        for root, _, files in os.walk(src_path):
                            for file in files:
                                file_path = os.path.join(root, file)
                                arcname = os.path.join(
                                    os.path.basename(dst_path),
                                    os.path.relpath(file_path, src_path),
                                )
                                tar.add(file_path, arcname=arcname)
                    else:
                        tar.add(src_path, arcname=os.path.basename(dst_path))
                with open(tar_path, "rb") as f:
                    data = f.read()
                await asyncio.to_thread(
                    self.container.put_archive,
                    os.path.dirname(resolved_dst) or "/",
                    data,
                )
                try:
                    await self.run_command(f"test -e {resolved_dst}")
                except Exception as exc:
                    raise RuntimeError(f"Failed to verify file creation: {dst_path}") from exc
        except FileNotFoundError:
            raise
        except Exception as e:
            raise RuntimeError(f"Failed to copy file: {e}") from e

    @staticmethod
    async def _create_tar_stream(name: str, content: bytes) -> io.BytesIO:
        tar_stream = io.BytesIO()
        with tarfile.open(fileobj=tar_stream, mode="w") as tar:
            tarinfo = tarfile.TarInfo(name=name)
            tarinfo.size = len(content)
            tar.addfile(tarinfo, io.BytesIO(content))
        tar_stream.seek(0)
        return tar_stream

    @staticmethod
    async def _read_from_tar(tar_stream) -> bytes:
        with tempfile.NamedTemporaryFile() as tmp:
            for chunk in tar_stream:
                tmp.write(chunk)
            tmp.seek(0)
            with tarfile.open(fileobj=tmp) as tar:
                member = tar.next()
                if not member:
                    raise RuntimeError("Empty tar archive")
                file_content = tar.extractfile(member)
                if not file_content:
                    raise RuntimeError("Failed to extract file content")
                return file_content.read()

    async def cleanup(self) -> None:
        errors = []
        try:
            if self.terminal:
                try:
                    await self.terminal.close()
                except Exception as e:
                    errors.append(f"Terminal cleanup error: {e}")
                finally:
                    self.terminal = None
            if self.container:
                try:
                    await asyncio.to_thread(self.container.stop, timeout=5)
                except Exception as e:
                    errors.append(f"Container stop error: {e}")
                try:
                    await asyncio.to_thread(self.container.remove, force=True)
                except Exception as e:
                    errors.append(f"Container remove error: {e}")
                finally:
                    self.container = None
        except Exception as e:
            errors.append(f"General cleanup error: {e}")
        if errors:
            print(f"Warning: Errors during cleanup: {', '.join(errors)}")

    async def __aenter__(self) -> "DockerSandbox":
        return await self.create()

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        await self.cleanup()


__all__ = ["DockerSandbox", "SandboxSettings"]
