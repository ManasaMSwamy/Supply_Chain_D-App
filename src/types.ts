export interface UserProfile {
  id: string;
  username: string;
  email: string;
  role: string;
  is_active: boolean;
  created_at: string;
  updated_at?: string | null;
  organization_name?: string | null;
  license_number?: string | null;
  regulatory_number?: string | null;
  contact_person?: string | null;
  phone?: string | null;
  address?: string | null;
  city?: string | null;
  state?: string | null;
  country?: string | null;
  postal_code?: string | null;
  profile_photo?: string | null;
  profile_description?: string | null;
  designation?: string | null;
  operating_region?: string | null;
  department?: string | null;
  approval_status?: string | null;
}

export interface Medicine {
  id: string;
  name: string;
  code: string;
  description?: string;
  min_temp: number;
  max_temp: number;
  min_humidity: number;
  max_humidity: number;
  generic_name?: string;
  brand_name?: string;
  manufacturer_name?: string;
  license_number?: string;
  dosage_form?: string;
  strength?: string;
  shelf_life?: string;
  image_data?: string;
  /** F4: composition / active ingredients */
  composition?: string;
  /** F4: approval lifecycle */
  approval_status?: string;
  submitted_at?: string;
  approved_by?: string;
  approved_at?: string;
  rejection_reason?: string;
  manufacturer_id?: string;
}

/** F4 — Admin medicine approval record (includes sensitive compliance evidence) */
export interface AdminMedicine {
  id: string;
  name: string;
  code: string;
  description?: string;
  min_temp: number;
  max_temp: number;
  min_humidity: number;
  max_humidity: number;
  generic_name?: string;
  brand_name?: string;
  manufacturer_name?: string;
  license_number?: string;
  dosage_form?: string;
  strength?: string;
  shelf_life?: string;
  image_data?: string;
  composition?: string;
  qr_code_value?: string;
  manufacturer_id?: string;
  approval_status: string;
  submitted_at?: string;
  approved_by?: string;
  approved_at?: string;
  rejection_reason?: string;
  packaging_image?: string;
  license_image?: string;
  manufacturer_org?: string;
  created_at: string;
  updated_at: string;
}

export interface AdminMedicineSummary {
  pending: number;
  approved: number;
  rejected: number;
  total: number;
}

export interface Batch {
  id: string;
  batch_number: string;
  medicine_id: string;
  manufacturer_id: string;
  current_owner_id: string;
  quantity: number;
  manufacture_date: string;
  expiry_date: string;
  status: string;
  qr_code_hash?: string;
  ipfs_hash?: string;
  smart_contract_address?: string;
  parent_batch_id?: string;
  medicine?: Medicine;
  current_owner?: UserProfile;
  ai_decision_status?: string;
  ai_decision_priority?: string;
  ai_recommendation_msg?: string;
  ai_last_analyzed?: string;
}

export interface AuditLog {
  id: string;
  user_id?: string;
  action: string;
  table_name?: string;
  record_id?: string;
  old_value?: string;
  new_value?: string;
  timestamp: string;
}

export interface BlockchainTransaction {
  id: string;
  batch_id: string;
  tx_hash: string;
  block_hash?: string;
  from_address: string;
  to_address?: string;
  action: string;
  block_number?: number;
  timestamp: string;
}

export interface AlertItem {
  id: string;
  batch_id: string;
  telemetry_id?: string;
  type: string;
  severity: string;
  message: string;
  status: string;
  timestamp: string;
}

export interface RedistributionSuggestion {
  id: string;
  batch_id: string;
  source_owner_id: string;
  target_owner_id: string;
  suggested_quantity: number;
  reason?: string;
  ai_confidence_score: number;
  status: string;
  created_at: string;
}

export interface TelemetryReading {
  id: string;
  batch_id: string;
  temperature: number;
  humidity: number;
  gps_latitude?: number;
  gps_longitude?: number;
  device_id: string;
  timestamp: string;
}

export interface DashboardSummary {
  total_batches: number;
  total_telemetry_points: number;
  active_alerts_count: number;
  batches_by_status: Record<string, number>;
  registered_iot_devices: number;
  online_iot_devices: number;
  unsafe_batches_count: number;
}

/** F3 — Admin Registration Approval Center */
export interface AdminRegistration {
  id: string;
  username: string;
  email: string;
  role: string;
  organization_name?: string | null;
  license_number?: string | null;
  regulatory_number?: string | null;
  contact_person?: string | null;
  phone?: string | null;
  address?: string | null;
  city?: string | null;
  state?: string | null;
  country?: string | null;
  postal_code?: string | null;
  approval_status: string;
  is_active: boolean;
  approved_by?: string | null;
  approved_at?: string | null;
  rejection_reason?: string | null;
  has_compliance_doc: boolean;
  created_at: string;
}

export type AdminRegistrationDetail = AdminRegistration;

export interface AdminRegistrationSummary {
  pending: number;
  approved_manufacturers: number;
  approved_distributors: number;
  approved_pharmacies: number;
  approved_hospitals: number;
  rejected: number;
  suspended: number;
}

/** Medicine Assistant Chatbot */
export interface ChatbotMessage {
  role: "user" | "assistant";
  content: string;
}

export interface ChatbotHistoryTurn {
  role: "user" | "assistant";
  content: string;
}

export interface MedicineDbMatch {
  id: string;
  name: string;
  code: string;
  generic_name?: string;
  brand_name?: string;
  strength?: string;
  dosage_form?: string;
  composition?: string;
  description?: string;
  manufacturer_name?: string;
}

export interface IngredientDetail {
  name?: string | null;
  strength?: string | null;
  description?: string | null;
}

export interface MedicineEvidence {
  readable_information?: string[];
  unclear_information?: string[];
  not_found?: string[];
}

export interface SupplyChainDAppVerification {
  database_match?: boolean;
  manufacturer_match?: boolean;
  composition_match?: boolean;
  /** Backend status values:
   * "match"              — registry record found, all evidence agrees → VERIFIED
   * "not_enough_evidence" — registry record found, image evidence insufficient
   * "not_registered"     — no registry record found for this medicine
   */
  status?: "match" | "not_enough_evidence" | "not_registered" | null;
}

export interface AnalyzedMedicine {
  name: string | null;
  generic_name?: string | null;
  strength?: string | null;
  dosage_form?: string | null;
  manufacturer?: string | null;
  pack_info?: string | null;
  dosage?: string | null;
  duration?: string | null;
  route?: string | null;
  purpose?: string | null;
  precautions?: string[] | string | null;
  side_effects?: string[] | string | null;
  interactions?: string[] | string | null;
  ingredients?: IngredientDetail[] | null;
  prescription_status?: string | null;
  confidence?: string | null;
  confidence_reason?: string | null;
  image_quality?: string | null;
  evidence?: MedicineEvidence | null;
  supplychain_dapp_verification?: SupplyChainDAppVerification | null;
  db_match?: MedicineDbMatch | null;
}

export interface PrescriptionAnalysis {
  summary?: string;
  medicines: AnalyzedMedicine[];
  uncertain_text?: string[];
  urgent_warning?: boolean;
  notes?: string;
  db_available?: boolean;
}

export interface ChatbotResponse {
  answer: string;
  raw?: Record<string, unknown>;
}

export interface IoTDevice {
  id: string;
  device_id: string;
  device_name: string;
  device_type: string;
  sensor_type?: string;
  batch_id?: string;
  facility_id?: string;
  manufacturer_id: string;
  status: string;
  location?: string;
  last_seen?: string;
  last_temperature?: number;
  last_humidity?: number;
  created_at: string;
  updated_at: string;
}

export interface ChatbotStatus {
  configured: boolean;
  roles: string[];
}
