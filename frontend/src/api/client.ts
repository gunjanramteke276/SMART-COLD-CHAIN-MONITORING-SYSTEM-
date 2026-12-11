export type Role = "MEDICAL_OFFICER" | "NURSE";

export interface PHC {
  id: string;
  code: string;
  name: string;
  district: string;
  state: string;
  address?: string | null;
  contact_phone?: string | null;
  is_active?: boolean;
}

export interface StorageRequirement {
  id: string;
  min_temp_c: number;
  max_temp_c: number;
  ideal_temp_c: number | null;
  min_humidity_pct: number | null;
  max_humidity_pct: number | null;
  notes: string | null;
}

export interface Vaccine {
  id: string;
  code: string;
  name: string;
  category: string;
  manufacturer: string | null;
  doses_per_vial: number;
  is_freeze_sensitive: boolean;
  is_heat_sensitive: boolean;
  is_active: boolean;
  storage_requirement: StorageRequirement | null;
}

export type ContainerType = "ILR" | "DEEP_FREEZER" | "COLD_BOX" | "VACCINE_CARRIER";
export type ContainerStatus = "ACTIVE" | "MAINTENANCE" | "OFFLINE" | "DECOMMISSIONED";

export interface Container {
  id: string;
  phc_id: string;
  phc_code: string;
  phc_name: string;
  container_code: string;
  name: string;
  container_type: ContainerType;
  capacity_liters: number | null;
  status: ContainerStatus;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export type ApprovalStatus = "PENDING" | "APPROVED" | "REJECTED";

export interface InventoryRecord {
  id: string;
  phc_id: string;
  phc_code: string;
  phc_name: string;
  container_id: string;
  container_code: string;
  container_name: string;
  vaccine_id: string;
  vaccine_code: string;
  vaccine_name: string;
  vaccine_category: string;
  min_temp_c: number | null;
  max_temp_c: number | null;
  batch_id: string;
  batch_number: string;
  manufacturing_date: string | null;
  expiry_date: string;
  received_date: string;
  quantity_doses: number;
  approval_status: ApprovalStatus;
  submitted_by_id: string;
  submitted_by_name: string;
  reviewed_by_id: string | null;
  reviewed_by_name: string | null;
  rejection_reason: string | null;
  notes: string | null;
  submitted_at: string;
  reviewed_at: string | null;
}

export interface InventorySummary {
  total_records: number;
  pending_count: number;
  approved_count: number;
  rejected_count: number;
  total_approved_doses: number;
  recent_records: InventoryRecord[];
}

export type SensorSourceType = "SIMULATED" | "HARDWARE";

export interface LiveContainerStatus {
  container_id: string;
  container_code: string;
  container_name: string;
  container_type: ContainerType;
  phc_id: string;
  phc_code: string;
  phc_name: string;
  device_id: string | null;
  device_code: string | null;
  source_type: SensorSourceType | null;
  is_online: boolean;
  last_updated_at: string | null;
  temperature_c: number | null;
  humidity_pct: number | null;
  door_open: boolean | null;
  power_on: boolean | null;
  battery_pct: number | null;
  is_simulated: boolean | null;
  storage_status: "NORMAL" | "WARNING" | "CRITICAL" | "OFFLINE";
}

export interface SensorDevice {
  id: string;
  phc_id: string;
  phc_code: string;
  container_id: string;
  container_code: string;
  container_name: string;
  device_code: string;
  source_type: SensorSourceType;
  is_online: boolean;
  last_seen_at: string | null;
  has_api_key: boolean;
  api_key_issued_at: string | null;
  firmware_version: string | null;
}

export interface DeviceKey {
  device_id: string;
  device_code: string;
  api_key: string;
  note: string;
}

export interface SensorReading {
  id: string;
  device_id: string;
  phc_id: string;
  container_id: string;
  temperature_c: number;
  humidity_pct: number;
  door_open: boolean;
  power_on: boolean;
  is_simulated: boolean;
  recorded_at: string;
}

export interface MLPrediction {
  id: string;
  phc_id: string;
  phc_code: string;
  phc_name: string;
  container_id: string;
  container_code: string;
  container_name: string;
  current_temp_c: number;
  predicted_temp_c: number;
  predicted_fluctuation_c: number;
  horizon_minutes: number;
  confidence_low_c: number | null;
  confidence_high_c: number | null;
  model_name: string;
  sample_count: number;
  mae: number | null;
  rmse: number | null;
  is_simulated_data: boolean;
  predicted_at: string;
}

export type AlertType =
  | "TEMPERATURE_HIGH"
  | "TEMPERATURE_LOW"
  | "DOOR_OPEN"
  | "POWER_LOSS"
  | "SENSOR_OFFLINE";
export type AlertSeverity = "WARNING" | "CRITICAL";
export type AlertStatus = "OPEN" | "ACKNOWLEDGED";
export type RiskLevel = "LOW" | "MODERATE" | "HIGH" | "CRITICAL";

export interface PrecautionaryAction {
  id: string;
  alert_id: string;
  action_code: string;
  instruction: string;
  is_done: boolean;
  done_at: string | null;
  done_by_name: string | null;
  created_at: string;
}

export interface Alert {
  id: string;
  phc_id: string;
  phc_code: string;
  phc_name: string;
  container_id: string;
  container_code: string;
  container_name: string;
  alert_type: AlertType;
  severity: AlertSeverity;
  status: AlertStatus;
  message: string;
  reading_id: string | null;
  opened_at: string;
  acknowledged_at: string | null;
  acknowledged_by_name: string | null;
  actions: PrecautionaryAction[];
}

export interface RiskAssessment {
  id: string;
  phc_id: string;
  phc_code: string;
  container_id: string;
  container_code: string;
  container_name: string;
  score: number;
  level: RiskLevel;
  reasons: string[];
  created_at: string;
}

export type NotificationKind =
  | "ALERT_OPENED"
  | "ALERT_REMINDER"
  | "ALERT_ESCALATION"
  | "DAILY_DIGEST";

export interface AppNotification {
  id: string;
  user_id: string;
  phc_id: string | null;
  phc_code: string | null;
  alert_id: string | null;
  kind: NotificationKind;
  title: string;
  body: string;
  is_read: boolean;
  read_at: string | null;
  created_at: string;
}

export interface NotificationDigest {
  open_alerts: number;
  critical_alerts: number;
  high_risk_containers: number;
  expiring_batches: number;
  unread_notifications: number;
  summary: string;
}

export interface User {
  id: string;
  employee_code: string;
  full_name: string;
  email: string | null;
  role: Role;
  is_active: boolean;
  must_change_password: boolean;
  phc_ids: string[];
}

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  must_change_password: boolean;
  user: User;
}

export interface MeResponse {
  user: User;
  phcs: PHC[];
}

const API_BASE = "/api";
const REFRESH_KEY = "coldchain.refresh";

let accessToken: string | null = null;
let refreshToken: string | null = localStorage.getItem(REFRESH_KEY);

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

function storeTokens(pair: TokenPair | null): void {
  if (pair) {
    accessToken = pair.access_token;
    refreshToken = pair.refresh_token;
    localStorage.setItem(REFRESH_KEY, pair.refresh_token);
  } else {
    accessToken = null;
    refreshToken = null;
    localStorage.removeItem(REFRESH_KEY);
  }
}

export function hasStoredSession(): boolean {
  return refreshToken !== null;
}

async function readError(response: Response): Promise<ApiError> {
  let code = "REQUEST_FAILED";
  let message = "The request failed. Try again.";
  try {
    const body = (await response.json()) as { detail?: unknown };
    const detail = body.detail;
    if (typeof detail === "string") {
      message = detail;
    } else if (detail && typeof detail === "object") {
      const shaped = detail as { code?: string; message?: string };
      code = shaped.code ?? code;
      message = shaped.message ?? message;
    }
  } catch {
    // Keep the default message when the body is not JSON.
  }
  return new ApiError(response.status, code, message);
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
  retry = true,
): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body !== undefined && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (accessToken) {
    headers.set("Authorization", `Bearer ${accessToken}`);
  }

  const response = await fetch(`${API_BASE}${path}`, { ...options, headers });

  if (response.status === 401 && retry && refreshToken) {
    try {
      await refreshSession();
      return await apiRequest<T>(path, options, false);
    } catch {
      storeTokens(null);
    }
  }

  if (!response.ok) {
    throw await readError(response);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export async function login(employeeCode: string, password: string): Promise<TokenPair> {
  const pair = await apiRequest<TokenPair>(
    "/auth/login",
    { method: "POST", body: JSON.stringify({ employee_code: employeeCode, password }) },
    false,
  );
  storeTokens(pair);
  return pair;
}

export async function refreshSession(): Promise<TokenPair> {
  if (!refreshToken) {
    throw new ApiError(401, "NO_SESSION", "Sign in again.");
  }
  const response = await fetch(`${API_BASE}/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refreshToken }),
  });
  if (!response.ok) {
    throw await readError(response);
  }
  const pair = (await response.json()) as TokenPair;
  storeTokens(pair);
  return pair;
}

export async function logout(): Promise<void> {
  const token = refreshToken;
  try {
    if (token) {
      await apiRequest<void>("/auth/logout", {
        method: "POST",
        body: JSON.stringify({ refresh_token: token }),
      });
    }
  } catch {
    // The local session is cleared even when the server call fails.
  } finally {
    storeTokens(null);
  }
}

export async function changePassword(current: string, next: string): Promise<TokenPair> {
  const pair = await apiRequest<TokenPair>("/auth/change-password", {
    method: "POST",
    body: JSON.stringify({ current_password: current, new_password: next }),
  });
  storeTokens(pair);
  return pair;
}

export async function fetchMe(): Promise<MeResponse> {
  return apiRequest<MeResponse>("/auth/me");
}

export async function fetchUsers(): Promise<User[]> {
  return apiRequest<User[]>("/users");
}

export async function createUser(payload: {
  employee_code: string;
  full_name: string;
  email?: string | null;
  role: Role;
  phc_ids: string[];
  temporary_password: string;
}): Promise<User> {
  return apiRequest<User>("/users", { method: "POST", body: JSON.stringify(payload) });
}

export async function updateUser(
  userId: string,
  payload: {
    full_name?: string;
    email?: string | null;
    is_active?: boolean;
    phc_ids?: string[];
  },
): Promise<User> {
  return apiRequest<User>(`/users/${encodeURIComponent(userId)}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function resetUserPassword(
  userId: string,
  temporaryPassword: string,
): Promise<User> {
  return apiRequest<User>(`/users/${encodeURIComponent(userId)}/reset-password`, {
    method: "POST",
    body: JSON.stringify({ temporary_password: temporaryPassword }),
  });
}

export async function fetchPhcs(): Promise<PHC[]> {
  return apiRequest<PHC[]>("/phcs");
}

export async function createPhc(payload: {
  code: string;
  name: string;
  district: string;
  state: string;
  address?: string;
  contact_phone?: string;
}): Promise<PHC> {
  return apiRequest<PHC>("/phcs", { method: "POST", body: JSON.stringify(payload) });
}

export async function fetchVaccines(): Promise<Vaccine[]> {
  return apiRequest<Vaccine[]>("/vaccines");
}

export async function createVaccine(payload: {
  code: string;
  name: string;
  category: string;
  manufacturer?: string;
  doses_per_vial: number;
  is_freeze_sensitive: boolean;
  is_heat_sensitive: boolean;
  storage_requirement: {
    min_temp_c: number;
    max_temp_c: number;
    ideal_temp_c?: number | null;
    min_humidity_pct?: number | null;
    max_humidity_pct?: number | null;
    notes?: string;
  };
}): Promise<Vaccine> {
  return apiRequest<Vaccine>("/vaccines", { method: "POST", body: JSON.stringify(payload) });
}

export async function fetchContainers(phcId?: string): Promise<Container[]> {
  const qs = phcId ? `?phc_id=${encodeURIComponent(phcId)}` : "";
  return apiRequest<Container[]>(`/containers${qs}`);
}

export async function createContainer(payload: {
  phc_id: string;
  container_code: string;
  name: string;
  container_type: ContainerType;
  capacity_liters?: number | null;
  status?: ContainerStatus;
  notes?: string;
}): Promise<Container> {
  return apiRequest<Container>("/containers", { method: "POST", body: JSON.stringify(payload) });
}

export async function fetchInventory(params?: {
  phc_id?: string;
  approval_status?: ApprovalStatus;
  mine?: boolean;
  search?: string;
}): Promise<InventoryRecord[]> {
  const sp = new URLSearchParams();
  if (params?.phc_id) sp.set("phc_id", params.phc_id);
  if (params?.approval_status) sp.set("approval_status", params.approval_status);
  if (params?.mine) sp.set("mine", "true");
  if (params?.search) sp.set("search", params.search);
  const qs = sp.toString() ? `?${sp.toString()}` : "";
  return apiRequest<InventoryRecord[]>(`/inventory${qs}`);
}

export async function fetchInventorySummary(): Promise<InventorySummary> {
  return apiRequest<InventorySummary>("/inventory/summary");
}

export async function createInventoryRecord(payload: {
  phc_id: string;
  container_id: string;
  vaccine_id: string;
  batch_number: string;
  manufacturing_date?: string | null;
  expiry_date: string;
  received_date: string;
  quantity_doses: number;
  notes?: string;
}): Promise<InventoryRecord> {
  return apiRequest<InventoryRecord>("/inventory", { method: "POST", body: JSON.stringify(payload) });
}

export async function updateInventoryRecord(
  recordId: string,
  payload: {
    container_id?: string;
    quantity_doses?: number;
    notes?: string;
    reason?: string;
  },
): Promise<InventoryRecord> {
  return apiRequest<InventoryRecord>(`/inventory/${encodeURIComponent(recordId)}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function approveInventoryRecord(recordId: string, reason?: string): Promise<InventoryRecord> {
  return apiRequest<InventoryRecord>(`/inventory/${encodeURIComponent(recordId)}/approve`, {
    method: "POST",
    body: JSON.stringify({ reason: reason || undefined }),
  });
}

export async function rejectInventoryRecord(recordId: string, reason: string): Promise<InventoryRecord> {
  return apiRequest<InventoryRecord>(`/inventory/${encodeURIComponent(recordId)}/reject`, {
    method: "POST",
    body: JSON.stringify({ reason }),
  });
}

export async function updateContainerStatus(
  containerId: string,
  status: ContainerStatus,
): Promise<Container> {
  return apiRequest<Container>(`/containers/${encodeURIComponent(containerId)}`, {
    method: "PATCH",
    body: JSON.stringify({ status }),
  });
}

export async function fetchSensorDevices(phcId?: string): Promise<SensorDevice[]> {
  const qs = phcId ? `?phc_id=${encodeURIComponent(phcId)}` : "";
  return apiRequest<SensorDevice[]>(`/sensors/devices${qs}`);
}

export async function issueDeviceKey(deviceId: string): Promise<DeviceKey> {
  return apiRequest<DeviceKey>(`/sensors/devices/${encodeURIComponent(deviceId)}/key`, {
    method: "POST",
  });
}

export async function revokeDeviceKey(deviceId: string): Promise<SensorDevice> {
  return apiRequest<SensorDevice>(`/sensors/devices/${encodeURIComponent(deviceId)}/key`, {
    method: "DELETE",
  });
}

export async function fetchLiveMonitoring(phcId?: string): Promise<LiveContainerStatus[]> {
  const qs = phcId ? `?phc_id=${encodeURIComponent(phcId)}` : "";
  return apiRequest<LiveContainerStatus[]>(`/sensors/live${qs}`);
}

export async function fetchSensorReadings(params: {
  container_id?: string;
  phc_id?: string;
  range?: "hourly" | "daily" | "weekly" | "all";
}): Promise<SensorReading[]> {
  const sp = new URLSearchParams();
  if (params.container_id) sp.set("container_id", params.container_id);
  if (params.phc_id) sp.set("phc_id", params.phc_id);
  if (params.range) sp.set("range", params.range);
  const qs = sp.toString() ? `?${sp.toString()}` : "";
  return apiRequest<SensorReading[]>(`/sensors/readings${qs}`);
}

export async function simulateSensorReadings(pointsPerDevice = 1): Promise<SensorReading[]> {
  return apiRequest<SensorReading[]>(`/sensors/simulate?points_per_device=${pointsPerDevice}`, {
    method: "POST",
  });
}

export async function fetchPredictions(params?: {
  phc_id?: string;
  container_id?: string;
}): Promise<MLPrediction[]> {
  const sp = new URLSearchParams();
  if (params?.phc_id) sp.set("phc_id", params.phc_id);
  if (params?.container_id) sp.set("container_id", params.container_id);
  const qs = sp.toString() ? `?${sp.toString()}` : "";
  return apiRequest<MLPrediction[]>(`/predictions${qs}`);
}

export async function runPredictions(horizonMinutes = 60): Promise<MLPrediction[]> {
  return apiRequest<MLPrediction[]>(`/predictions/run?horizon_minutes=${horizonMinutes}`, {
    method: "POST",
  });
}

export async function fetchAlerts(params?: {
  phc_id?: string;
  container_id?: string;
  status?: AlertStatus;
  severity?: AlertSeverity;
}): Promise<Alert[]> {
  const sp = new URLSearchParams();
  if (params?.phc_id) sp.set("phc_id", params.phc_id);
  if (params?.container_id) sp.set("container_id", params.container_id);
  if (params?.status) sp.set("status", params.status);
  if (params?.severity) sp.set("severity", params.severity);
  const qs = sp.toString() ? `?${sp.toString()}` : "";
  return apiRequest<Alert[]>(`/alerts${qs}`);
}

export async function acknowledgeAlert(alertId: string): Promise<Alert> {
  return apiRequest<Alert>(`/alerts/${encodeURIComponent(alertId)}/acknowledge`, { method: "POST" });
}

export async function completePrecautionaryAction(actionId: string): Promise<PrecautionaryAction> {
  return apiRequest<PrecautionaryAction>(`/actions/${encodeURIComponent(actionId)}/complete`, {
    method: "POST",
  });
}

export async function evaluateAlerts(phcId?: string): Promise<RiskAssessment[]> {
  const qs = phcId ? `?phc_id=${encodeURIComponent(phcId)}` : "";
  return apiRequest<RiskAssessment[]>(`/alerts/evaluate${qs}`, { method: "POST" });
}

export async function fetchRisk(phcId?: string): Promise<RiskAssessment[]> {
  const qs = phcId ? `?phc_id=${encodeURIComponent(phcId)}` : "";
  return apiRequest<RiskAssessment[]>(`/risk${qs}`);
}

export async function fetchNotifications(params?: {
  unread_only?: boolean;
  limit?: number;
}): Promise<AppNotification[]> {
  const sp = new URLSearchParams();
  if (params?.unread_only) sp.set("unread_only", "true");
  if (params?.limit) sp.set("limit", String(params.limit));
  const qs = sp.toString() ? `?${sp.toString()}` : "";
  return apiRequest<AppNotification[]>(`/notifications${qs}`);
}

export async function fetchUnreadCount(): Promise<number> {
  const body = await apiRequest<{ count: number }>("/notifications/unread-count");
  return body.count;
}

export async function markNotificationRead(notificationId: string): Promise<AppNotification> {
  return apiRequest<AppNotification>(`/notifications/${encodeURIComponent(notificationId)}/read`, {
    method: "POST",
  });
}

export async function markAllNotificationsRead(): Promise<number> {
  const body = await apiRequest<{ count: number }>("/notifications/read-all", { method: "POST" });
  return body.count;
}

export async function fetchDigest(): Promise<NotificationDigest> {
  return apiRequest<NotificationDigest>("/notifications/digest");
}

export async function sendDigest(): Promise<AppNotification> {
  return apiRequest<AppNotification>("/notifications/digest", { method: "POST" });
}

export async function runEscalationCheck(): Promise<AppNotification[]> {
  return apiRequest<AppNotification[]>("/notifications/escalate", { method: "POST" });
}

export interface ReportType {
  key: string;
  title: string;
  description: string;
}

export interface ReportSummaryItem {
  label: string;
  value: string;
}

export interface ReportPreview {
  key: string;
  title: string;
  description: string;
  generated_at: string;
  filters: string[];
  summary: ReportSummaryItem[];
  columns: string[];
  rows: string[][];
  row_count: number;
}

export interface ReportParams {
  phc_id?: string;
  date_from?: string;
  date_to?: string;
}

function reportQuery(params?: ReportParams): string {
  const sp = new URLSearchParams();
  if (params?.phc_id) sp.set("phc_id", params.phc_id);
  if (params?.date_from) sp.set("date_from", params.date_from);
  if (params?.date_to) sp.set("date_to", params.date_to);
  return sp.toString() ? `?${sp.toString()}` : "";
}

export async function fetchReportTypes(): Promise<ReportType[]> {
  return apiRequest<ReportType[]>("/reports");
}

export async function previewReport(reportKey: string, params?: ReportParams): Promise<ReportPreview> {
  return apiRequest<ReportPreview>(`/reports/${encodeURIComponent(reportKey)}${reportQuery(params)}`);
}

export async function downloadReport(
  reportKey: string,
  format: "csv" | "pdf",
  params?: ReportParams,
): Promise<void> {
  const sp = new URLSearchParams({ format });
  if (params?.phc_id) sp.set("phc_id", params.phc_id);
  if (params?.date_from) sp.set("date_from", params.date_from);
  if (params?.date_to) sp.set("date_to", params.date_to);
  const path = `/reports/${encodeURIComponent(reportKey)}/export?${sp.toString()}`;

  const send = async (): Promise<Response> => {
    const headers = new Headers();
    if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);
    return fetch(`${API_BASE}${path}`, { headers });
  };

  let response = await send();
  if (response.status === 401 && refreshToken) {
    await refreshSession();
    response = await send();
  }
  if (!response.ok) {
    throw await readError(response);
  }

  const disposition = response.headers.get("Content-Disposition") ?? "";
  const match = /filename="?([^";]+)"?/.exec(disposition);
  const filename = match ? match[1] : `coldchain-report.${format}`;

  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
