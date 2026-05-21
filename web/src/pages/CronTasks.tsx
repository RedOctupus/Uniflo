import { useCallback, useEffect, useState } from "react";
import {
  fetchCronTasks,
  enableCronTask,
  deleteCronTask,
  runCronTask,
  type CronTask,
  type ListCronTasksResponse,
} from "@/lib/api";
import { useSettingsOutlet } from "@/hooks/useSettingsOutlet";

const SECTION = "typeless-panel p-5 md:p-6";
const TABLE_HEADER = "text-left text-xs font-semibold text-gray-500 dark:text-gray-400 uppercase tracking-wider";
const TABLE_CELL = "px-4 py-3 text-sm";

/** 定时任务管理页面 */
export function CronTasks() {
  const { toast } = useSettingsOutlet();

  const [data, setData] = useState<ListCronTasksResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [expandedTasks, setExpandedTasks] = useState<Set<string>>(new Set());
  const [runningTasks, setRunningTasks] = useState<Set<string>>(new Set());
  const [showDeleteConfirm, setShowDeleteConfirm] = useState<string | null>(null);

  // 加载任务列表
  const loadTasks = useCallback(async () => {
    const result = await fetchCronTasks();
    if (result) {
      setData(result);
      setLoading(false);
    } else {
      toast("Failed to load scheduled tasks", "err");
      setLoading(false);
    }
  }, [toast]);

  useEffect(() => {
    loadTasks();
    // 自动刷新：每 30 秒刷新一次
    const interval = setInterval(loadTasks, 30000);
    return () => clearInterval(interval);
  }, [loadTasks]);

  // 切换任务展开/折叠
  const toggleExpand = useCallback((taskId: string) => {
    setExpandedTasks((prev) => {
      const newSet = new Set(prev);
      if (newSet.has(taskId)) {
        newSet.delete(taskId);
      } else {
        newSet.add(taskId);
      }
      return newSet;
    });
  }, []);

  // 启停任务
  const handleToggleEnable = useCallback(
    async (task: CronTask) => {
      const result = await enableCronTask(task.id, !task.enabled);
      if (result) {
        toast(task.enabled ? "Task disabled" : "Task enabled", "ok");
        loadTasks();
      } else {
        toast("Operation failed", "err");
      }
    },
    [loadTasks, toast]
  );

  // 删除任务
  const handleDelete = useCallback(
    async (taskId: string) => {
      const result = await deleteCronTask(taskId);
      if (result) {
        if (result.result === "removed") {
          toast("Task deleted", "ok");
          setShowDeleteConfirm(null);
          loadTasks();
        } else if (result.result === "protected") {
          toast("System tasks cannot be deleted", "err");
          setShowDeleteConfirm(null);
        } else {
          toast("Task not found", "err");
        }
      } else {
        toast("Delete failed", "err");
      }
    },
    [loadTasks, toast]
  );

  // 手动运行任务
  const handleRun = useCallback(
    async (task: CronTask) => {
      if (!task.enabled) {
        toast("Task is disabled and cannot run", "err");
        return;
      }

      setRunningTasks((prev) => new Set(prev).add(task.id));
      const result = await runCronTask(task.id, false);
      setRunningTasks((prev) => {
        const newSet = new Set(prev);
        newSet.delete(task.id);
        return newSet;
      });

      if (result) {
        if (result.success) {
          toast("Task ran successfully", "ok");
        } else {
          toast(result.error || "Task run failed", "err");
        }
        loadTasks();
      } else {
        toast("Run request failed", "err");
      }
    },
    [loadTasks, toast]
  );

  if (loading) {
    return (
      <div className={SECTION}>
        <div className="flex items-center justify-center py-12">
          <div className="typeless-muted">Loading...</div>
        </div>
      </div>
    );
  }

  if (!data) {
    return (
      <div className={SECTION}>
        <div className="rounded-xl border border-warn/40 bg-warn/10 px-4 py-3 text-sm">
          Failed to load scheduled tasks. Confirm the backend service is running.
        </div>
      </div>
    );
  }

  const { tasks, service_status } = data;

  // 分离系统任务和用户任务
  const systemTasks = tasks.filter((t) => t.is_system);
  const userTasks = tasks.filter((t) => !t.is_system);

  return (
    <div className="space-y-5">
      <section className={SECTION}>
        <div className="flex items-center justify-between">
          <div>
            <p className="typeless-kicker">Cron Tasks</p>
            <h2 className="typeless-heading mt-1 text-[28px]">Scheduled Tasks</h2>
          </div>
          <div className="text-right">
            <div className="text-sm typeless-muted">
              Service status:{" "}
              <span className={service_status.enabled ? "text-green-500" : "text-warn"}>
                {service_status.enabled ? "Running" : "Stopped"}
              </span>
            </div>
            <div className="text-xs typeless-muted">{service_status.jobs_count} tasks</div>
          </div>
        </div>

        {/* 刷新按钮 */}
        <div className="mt-4 flex gap-2">
          <button
            onClick={loadTasks}
            className="px-4 py-2 bg-accent text-white rounded-lg text-sm hover:bg-accent/90 transition-colors"
          >
            Refresh List
          </button>
        </div>

        {/* 用户任务表格 */}
        {userTasks.length > 0 && (
          <div className="mt-6">
            <h3 className="font-semibold text-ink dark:text-onDark mb-3">User Tasks</h3>
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr className="border-b border-gray-200 dark:border-gray-700">
                    <th className={`${TABLE_HEADER} ${TABLE_CELL}`}>Task Name</th>
                    <th className={`${TABLE_HEADER} ${TABLE_CELL}`}>Schedule</th>
                    <th className={`${TABLE_HEADER} ${TABLE_CELL}`}>Next Run</th>
                    <th className={`${TABLE_HEADER} ${TABLE_CELL}`}>Last Run</th>
                    <th className={`${TABLE_HEADER} ${TABLE_CELL}`}>Status</th>
                    <th className={`${TABLE_HEADER} ${TABLE_CELL}`}>Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-200 dark:divide-gray-700">
                  {userTasks.map((task) => (
                    <TaskRow
                      key={task.id}
                      task={task}
                      expanded={expandedTasks.has(task.id)}
                      running={runningTasks.has(task.id)}
                      onToggleExpand={() => toggleExpand(task.id)}
                      onToggleEnable={() => handleToggleEnable(task)}
                      onDelete={() => setShowDeleteConfirm(task.id)}
                      onRun={() => handleRun(task)}
                    />
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* 系统任务表格 */}
        {systemTasks.length > 0 && (
          <div className="mt-6">
            <h3 className="font-semibold text-ink dark:text-onDark mb-3">
              System Tasks
              <span className="text-xs font-normal text-warn ml-2">(read only)</span>
            </h3>
            <div className="overflow-x-auto opacity-75">
              <table className="w-full">
                <thead>
                  <tr className="border-b border-gray-200 dark:border-gray-700">
                    <th className={`${TABLE_HEADER} ${TABLE_CELL}`}>Task Name</th>
                    <th className={`${TABLE_HEADER} ${TABLE_CELL}`}>Schedule</th>
                    <th className={`${TABLE_HEADER} ${TABLE_CELL}`}>Next Run</th>
                    <th className={`${TABLE_HEADER} ${TABLE_CELL}`}>Last Run</th>
                    <th className={`${TABLE_HEADER} ${TABLE_CELL}`}>Status</th>
                    <th className={`${TABLE_HEADER} ${TABLE_CELL}`}>Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-200 dark:divide-gray-700">
                  {systemTasks.map((task) => (
                    <TaskRow
                      key={task.id}
                      task={task}
                      expanded={expandedTasks.has(task.id)}
                      running={runningTasks.has(task.id)}
                      onToggleExpand={() => toggleExpand(task.id)}
                      onToggleEnable={() => handleToggleEnable(task)}
                      onDelete={() => {}}
                      onRun={() => handleRun(task)}
                      isSystem
                    />
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {tasks.length === 0 && (
          <div className="mt-6 text-center py-12 typeless-muted">
            No scheduled tasks
          </div>
        )}
      </section>

      {/* 删除确认对话框 */}
      {showDeleteConfirm && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
          <div className="bg-white dark:bg-gray-800 rounded-lg p-6 max-w-sm w-full mx-4">
            <h3 className="text-lg font-semibold mb-2">Confirm Delete</h3>
            <p className="text-sm text-gray-600 dark:text-gray-300 mb-4">
              Delete this scheduled task? This action cannot be undone.
            </p>
            <div className="flex gap-3 justify-end">
              <button
                onClick={() => setShowDeleteConfirm(null)}
                className="px-4 py-2 text-sm rounded-lg hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={() => handleDelete(showDeleteConfirm)}
                className="px-4 py-2 text-sm bg-warn text-white rounded-lg hover:bg-warn/90 transition-colors"
              >
                Delete
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

/** 任务行组件 */
function TaskRow({
  task,
  expanded,
  running,
  onToggleExpand,
  onToggleEnable,
  onDelete,
  onRun,
  isSystem = false,
}: {
  task: CronTask;
  expanded: boolean;
  running: boolean;
  onToggleExpand: () => void;
  onToggleEnable: () => void;
  onDelete: () => void;
  onRun: () => void;
  isSystem?: boolean;
}) {
  const statusColors = {
    ok: "text-green-500",
    error: "text-warn",
    skipped: "text-gray-400",
  };

  return (
    <>
      <tr className="hover:bg-gray-50 dark:hover:bg-gray-800/50 transition-colors">
        <td className={TABLE_CELL}>
          <div className="flex items-center gap-2">
            <button
              onClick={onToggleExpand}
              className="text-gray-400 hover:text-gray-600 dark:hover:text-gray-300"
            >
              {expanded ? "▼" : "▶"}
            </button>
            <div>
              <div className="font-medium text-ink dark:text-onDark">{task.name}</div>
              <div className="text-xs typeless-muted">ID: {task.id}</div>
            </div>
          </div>
        </td>
        <td className={TABLE_CELL}>
          <div className="text-ink dark:text-onDark">{task.schedule.display}</div>
          <div className="text-xs typeless-muted">{task.payload.kind === "system_event" ? "System" : "Agent"}</div>
        </td>
        <td className={TABLE_CELL}>
          {task.state.next_run_display ? (
            <div>
              <div className="text-ink dark:text-onDark">{task.state.next_run_display}</div>
              {!task.enabled && (
                <div className="text-xs text-warn">Disabled</div>
              )}
            </div>
          ) : (
            <span className="typeless-muted">-</span>
          )}
        </td>
        <td className={TABLE_CELL}>
          {task.state.last_run_display ? (
            <div>
              <div className="text-ink dark:text-onDark">{task.state.last_run_display}</div>
              {task.state.last_status && (
                <div className={`text-xs ${statusColors[task.state.last_status] || "text-gray-400"}`}>
                  {task.state.last_status === "ok" && "Succeeded"}
                  {task.state.last_status === "error" && "Failed"}
                  {task.state.last_status === "skipped" && "Skipped"}
                </div>
              )}
            </div>
          ) : (
            <span className="typeless-muted">Not run yet</span>
          )}
        </td>
        <td className={TABLE_CELL}>
          <div className="flex items-center gap-2">
            <Toggle checked={task.enabled} onChange={onToggleEnable} disabled={isSystem} />
            <span className="text-sm text-black">{task.enabled ? "Enabled" : "Disabled"}</span>
          </div>
        </td>
        <td className={TABLE_CELL}>
          <div className="flex items-center gap-2">
            <button
              onClick={onRun}
              disabled={running || !task.enabled}
              className={[
                "px-3 py-1 rounded text-sm transition-colors",
                running
                  ? "bg-gray-200 text-black cursor-wait"
                  : task.enabled
                  ? "bg-accent text-white hover:bg-accent/90"
                  : "bg-gray-200 text-black cursor-not-allowed",
              ].join(" ")}
            >
              {running ? "Running" : task.enabled ? "Run" : "Disabled"}
            </button>
            {!isSystem && (
              <button
                onClick={onDelete}
                className="px-3 py-1 rounded text-sm text-warn hover:bg-warn/10 transition-colors"
              >
                Delete
              </button>
            )}
          </div>
        </td>
      </tr>
      {expanded && (
        <tr>
          <td colSpan={6} className="px-4 py-3 bg-gray-50 dark:bg-gray-800/30">
            <div className="space-y-2 text-sm">
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <span className="typeless-muted">Message Preview:</span>
                  <p className="text-ink dark:text-onDark mt-1">{task.payload.message_preview}</p>
                </div>
                <div>
                  <span className="typeless-muted">Delivery:</span>
                  <p className="text-ink dark:text-onDark mt-1">
                    {task.payload.deliver ? `Deliver to ${task.payload.channel || "default channel"}` : "No delivery"}
                  </p>
                </div>
              </div>
              {task.state.run_history.length > 0 && (
                <div className="mt-3">
                  <span className="typeless-muted">Recent Runs:</span>
                  <div className="mt-1 space-y-1">
                    {task.state.run_history.map((record, idx) => (
                      <div key={idx} className="flex items-center gap-3 text-xs">
                        <span className="typeless-muted">{record.run_at_display}</span>
                        <span
                          className={
                            record.status === "ok"
                              ? "text-green-500"
                              : record.status === "error"
                              ? "text-warn"
                              : "text-gray-400"
                          }
                        >
                          {record.status === "ok" && "✓ Succeeded"}
                          {record.status === "error" && "✗ Failed"}
                          {record.status === "skipped" && "○ Skipped"}
                        </span>
                        <span className="typeless-muted">{record.duration_ms}ms</span>
                        {record.error && (
                          <span className="text-warn" title={record.error}>
                            Error
                          </span>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}
              {task.state.last_error && (
                <div className="mt-2 p-2 bg-warn/10 rounded text-xs text-warn">
                  Last error: {task.state.last_error}
                </div>
              )}
            </div>
          </td>
        </tr>
      )}
    </>
  );
}

/** Toggle 开关组件 */
function Toggle({
  checked,
  onChange,
  disabled,
}: {
  checked: boolean;
  onChange: () => void;
  disabled?: boolean;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      disabled={disabled}
      onClick={onChange}
      className={[
        "relative inline-flex h-6 w-11 items-center rounded-full transition-colors",
        checked ? "bg-accent" : "bg-gray-300 dark:bg-gray-600",
        disabled ? "opacity-50 cursor-not-allowed" : "cursor-pointer",
      ].join(" ")}
    >
      <span
        className={[
          "inline-block h-4 w-4 transform rounded-full bg-white transition-transform",
          checked ? "translate-x-6" : "translate-x-1",
        ].join(" ")}
      />
    </button>
  );
}
