export type DbmsUiAuthScope = "off" | "settings" | "full";

export type DbmsLoginPayload = {
  token: string;
  expires_in: number;
  user: {
    username: string;
    role: string;
    plan_tier?: string;
    email?: string | null;
    nickname?: string | null;
  };
};

export type DbmsLoginLogEntry = {
  log_id: number;
  username: string;
  login_status: string;
  fail_reason?: string | null;
  ip_address?: string | null;
  user_agent?: string | null;
  login_time: string;
};

export type DbmsLoginLogsPayload = {
  items: DbmsLoginLogEntry[];
  total: number;
  page: number;
  size: number;
};

export type DbmsUserRecord = {
  user_id: string;
  username: string;
  role: string;
  status: string;
  email?: string | null;
  nickname?: string | null;
  plan_tier?: string;
  created_at: string;
  updated_at: string;
  last_login_at: string | null;
};

export type DbmsDeviceRow = {
  device_id: string;
  owner_user_id: string;
  device_type: string;
  device_name: string;
  mount_path: string;
  is_shared: boolean;
  created_at: string;
  updated_at: string;
};

export type DbmsSessionRow = {
  session_id: string;
  user_id: string;
  title: string | null;
  model: string | null;
  external_session_key: string | null;
  created_at: string;
  updated_at: string;
};

export type DbmsChatRunRow = {
  run_id: number;
  session_id: string;
  user_id: string;
  request_preview: string | null;
  response_preview: string | null;
  prompt_tokens: number;
  completion_tokens: number;
  duration_ms: number;
  status: string;
  source_run_id: string | null;
  created_at: string;
};

export type DbmsUsersListPayload = {
  items: DbmsUserRecord[];
  total: number;
  page: number;
  size: number;
};
