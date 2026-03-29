"""
FastAPI 后端接口 - 为前端提供 API 服务
FastAPI 应用，提供聊天 API 接口
"""

import asyncio
import argparse
import datetime
from pathlib import Path
from typing import Optional, Dict, Any
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, status, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import json
import asyncio

# 加载环境变量（与CLI保持一致）
for _env in (
    Path(__file__).resolve().parent.parent / ".env",
    Path(__file__).resolve().parent / ".env",
):
    if _env.is_file():
        load_dotenv(_env)

# 导入应用模块
from app.agent.uniflo import UniFlo
from app.logger import logger


# Pydantic 模型定义
class ChatRequest(BaseModel):
    """聊天请求模型"""
    prompt: str
    session_id: Optional[str] = None
    stream: Optional[bool] = False
    context: Optional[Dict[str, Any]] = None  # 附加上下文信息
    options: Optional[Dict[str, Any]] = None  # 处理选项


class ChatResponse(BaseModel):
    """优化的聊天响应模型"""
    content: str                                     # 主要响应内容
    status: str = "success"                          # 状态：success, error, processing, need_input等
    metadata: Optional[Dict[str, Any]] = None        # 元数据：处理时间、token数等
    session_id: Optional[str] = None                 # 会话ID（用于多轮对话）
    requires_followup: bool = False                  # 是否需要后续输入（如AskHuman情况）
    error: Optional[str] = None                      # 错误信息
    
    # 保留message字段作为content的别名
    @property
    def message(self) -> str:
        return self.content


class HealthResponse(BaseModel):
    """健康检查响应模型"""
    status: str
    version: str = "1.0.0"
    timestamp: str


# 应用生命周期管理
@asynccontextmanager
async def lifespan(app: FastAPI):
    """管理应用生命周期"""
    # 启动时初始化
    logger.info("正在初始化 UniFlo 代理...")
    app.state.agent = await UniFlo.create() # 这个细看一下是什么
    logger.info("UniFlo 代理初始化完成...")
    
    yield
    
    # 关闭时清理
    logger.info("正在清理 Manus 代理资源...")
    await app.state.agent.cleanup()
    logger.info("Manus 代理资源清理完成...")


# 创建 FastAPI 应用
app = FastAPI(
    title="Uniflo API",
    description="Uniflo 后端 API 服务",
    version="1.0.0",
    lifespan=lifespan
)

# 配置 CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],  # 前端开发服务器（Vite默认端口）
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# API 路由
@app.get("/")
async def root():
    """根端点 - 返回 API 信息"""
    return {
        "message": "Uniflo API 服务运行中",
        "version": "1.0.0",
        "endpoints": {
            "chat": "/api/chat (POST)",
            "health": "/api/health (GET)",
            "docs": "/docs (GET)"
        }
    }


@app.get("/api/health")
async def health_check() -> HealthResponse:
    """健康检查端点"""
    import datetime
    return HealthResponse(
        status="healthy",
        timestamp=datetime.datetime.now().isoformat()
    )


@app.post("/api/chat")
async def chat_endpoint(request: ChatRequest):
    """
    流式聊天端点 - 支持SSE的实时响应
    将Manus代理的执行过程逐步流式输出
    """
    if not request.prompt.strip():
        async def error_generator():
            error_event = {
                "type": "error",
                "content": "请输入有效的提示",
                "timestamp": datetime.datetime.now().isoformat()
            }
            yield f"data: {json.dumps(error_event)}\n\n"
        
        return StreamingResponse(
            error_generator(),
            media_type="text/event-stream"
        )
    logger.info(f"用户输入: {request.prompt[:100]}...")
    
    async def stream_agent_execution():
        """流式生成代理执行过程"""
        try:
            # 发送开始事件
            start_event = {
                "type": "start",
                "content": f"开始处理: {request.prompt[:50]}...",
                "timestamp": datetime.datetime.now().isoformat(),
                "session_id": request.session_id
            }
            yield f"data: {json.dumps(start_event)}\n\n"
            
            # 获取代理实例
            agent = app.state.agent
            
            # 重置代理状态（如果需要）
            if hasattr(agent, 'state'):
                from app.schema import AgentState
                agent.state = AgentState.IDLE
                agent.current_step = 0
                agent.memory.messages = []
            
            # 添加用户消息到内存
            agent.update_memory("user", request.prompt)
            
            # 发送初始化事件
            init_event = {
                "type": "thinking",
                "content": "初始化代理，准备开始执行...",
                "step": 0,
                "timestamp": datetime.datetime.now().isoformat()
            }
            yield f"data: {json.dumps(init_event)}\n\n"
            
            # 逐步执行代理
            step_count = 0
            max_steps = getattr(agent, 'max_steps', 20)
            
            while step_count < max_steps:
                step_count += 1
                
                # 检查代理状态
                if hasattr(agent, 'state') and agent.state.name == "FINISHED":
                    complete_event = {
                        "type": "complete",
                        "content": "代理执行完成",
                        "step": step_count,
                        "timestamp": datetime.datetime.now().isoformat()
                    }
                    yield f"data: {json.dumps(complete_event)}\n\n"
                    break
                
                # 发送步骤开始事件
                step_start_event = {
                    "type": "thinking",
                    "content": f"执行步骤 {step_count}/{max_steps}...",
                    "step": step_count,
                    "timestamp": datetime.datetime.now().isoformat()
                }
                yield f"data: {json.dumps(step_start_event)}\n\n"
                
                try:
                    # 执行单步
                    step_result = await agent.step()
                    
                    # 处理步骤结果，提取适合前端显示的内容
                    display_content = step_result
                    
                    # 如果结果包含工具执行观察，提取实际内容
                    if "Observed output of cmd" in step_result:
                        # 提取实际输出内容
                        lines = step_result.split('\n')
                        if len(lines) > 1:
                            # 跳过第一行（"Observed output of cmd X executed:"）
                            display_content = '\n'.join(lines[1:]).strip()
                    
                    # 清理内容，移除不必要的标记
                    if "Cmd `" in display_content and "completed with no output" in display_content:
                        display_content = "工具执行完成"
                    
                    # 发送步骤结果事件
                    step_result_event = {
                        "type": "response",
                        "content": display_content,
                        "step": step_count,
                        "timestamp": datetime.datetime.now().isoformat(),
                        "raw_result": step_result[:200]  # 保留原始结果用于调试
                    }
                    yield f"data: {json.dumps(step_result_event)}\n\n"
                    
                    # 检查是否需要用户输入（AskHuman工具）
                    if ("AskHuman" in step_result or 
                        "需要更多信息" in step_result or 
                        "Manus's thoughts" in step_result):
                        requires_input_event = {
                            "type": "requires_input",
                            "content": "代理需要更多信息才能继续执行",
                            "step": step_count,
                            "timestamp": datetime.datetime.now().isoformat()
                        }
                        yield f"data: {json.dumps(requires_input_event)}\n\n"
                        # 这里可以暂停执行，等待用户输入
                        # 实际实现需要更复杂的会话管理
                        break
                    
                    # 检查是否完成（Terminate工具）
                    if "Terminate" in step_result or "completed" in step_result.lower():
                        complete_event = {
                            "type": "complete",
                            "content": "代理执行完成",
                            "step": step_count,
                            "timestamp": datetime.datetime.now().isoformat()
                        }
                        yield f"data: {json.dumps(complete_event)}\n\n"
                        break
                    
                except Exception as step_error:
                    logger.error(f"步骤 {step_count} 执行出错: {str(step_error)}")
                    error_event = {
                        "type": "error",
                        "content": f"步骤 {step_count} 执行出错: {str(step_error)}",
                        "step": step_count,
                        "timestamp": datetime.datetime.now().isoformat()
                    }
                    yield f"data: {json.dumps(error_event)}\n\n"
                    break
                
                # 添加小延迟，让前端有时间显示
                await asyncio.sleep(0.1)
            
            # 如果达到最大步骤数
            if step_count >= max_steps:
                max_steps_event = {
                    "type": "complete",
                    "content": f"达到最大步骤数 ({max_steps})，执行结束",
                    "step": step_count,
                    "timestamp": datetime.datetime.now().isoformat()
                }
                yield f"data: {json.dumps(max_steps_event)}\n\n"
            
            # 发送最终完成事件
            final_event = {
                "type": "complete",
                "content": "流式执行完成",
                "total_steps": step_count,
                "timestamp": datetime.datetime.now().isoformat()
            }
            yield f"data: {json.dumps(final_event)}\n\n"
            
        except Exception as e:
            logger.error(f"流式响应出错: {str(e)}", exc_info=True)
            error_event = {
                "type": "error",
                "content": f"处理过程中出错: {str(e)}",
                "timestamp": datetime.datetime.now().isoformat()
            }
            yield f"data: {json.dumps(error_event)}\n\n"
    
    return StreamingResponse(
        stream_agent_execution(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )


@app.get("/api/status")
async def get_status():
    """获取代理状态"""
    try:
        # 这里可以添加更多状态信息
        agent = app.state.agent
        return {
            "status": "running",
            "agent_initialized": True,
            "timestamp": datetime.datetime.now().isoformat()
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取状态时出错: {str(e)}"
        )

# 主函数（用于直接运行）
if __name__ == "__main__":
    import uvicorn
    import argparse
    
    parser = argparse.ArgumentParser(description="启动 Uniflo FastAPI 服务器")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="服务器主机地址")
    parser.add_argument("--port", type=int, default=8000, help="服务器端口")
    parser.add_argument("--reload", action="store_true", help="启用热重载（开发模式）")
    
    args = parser.parse_args()
    
    logger.info(f"启动 Uniflo API 服务器: http://{args.host}:{args.port}")
    logger.info(f"API 文档: http://{args.host}:{args.port}/docs")
    
    uvicorn.run(
        "api:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
        log_level="info"
    )