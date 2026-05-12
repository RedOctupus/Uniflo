import type { WorkspaceRootInfo } from "@/lib/api";

/** 与后端内置 id 一致；API 不可用时仍可选根（与 uniflo serve 中 handle_workspace_roots 文案对齐） */
export const FALLBACK_BUILTIN_ROOTS: WorkspaceRootInfo[] = [
  {
    id: "workspace",
    source: "builtin",
    label: "AI 默认工作区",
    description: "助手和技能共用的主工作目录（最常用）",
    path: "",
  },
  {
    id: "media",
    source: "builtin",
    label: "聊天与上传缓存",
    description: "对话里上传的文件、图片等媒体缓存",
    path: "",
  },
  {
    id: "data",
    source: "builtin",
    label: "程序数据目录",
    description: "Uniflo 在本机的数据与配置存储",
    path: "",
  },
  {
    id: "home",
    source: "builtin",
    label: "我的用户文件夹",
    description: "当前登录用户的家目录（桌面、文档等常见位置）",
    path: "",
  },
];
