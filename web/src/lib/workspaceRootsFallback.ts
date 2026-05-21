import type { WorkspaceRootInfo } from "@/lib/api";

/** Matches backend builtin ids so roots remain selectable when the API is unavailable. */
export const FALLBACK_BUILTIN_ROOTS: WorkspaceRootInfo[] = [
  {
    id: "workspace",
    source: "builtin",
    label: "AI default workspace",
    description: "Primary working directory shared by assistants and skills",
    path: "",
  },
  {
    id: "media",
    source: "builtin",
    label: "Chat and upload cache",
    description: "Cached files, images, and media uploaded in conversations",
    path: "",
  },
  {
    id: "data",
    source: "builtin",
    label: "Application data directory",
    description: "Local Uniflo data and configuration storage",
    path: "",
  },
  {
    id: "home",
    source: "builtin",
    label: "My home folder",
    description: "Home directory for the current user, including Desktop and Documents",
    path: "",
  },
];
