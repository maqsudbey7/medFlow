export interface Me {
  user: { id: string; email: string; full_name: string; must_change_password: boolean; mfa_enabled: boolean };
  clinic: { id: string; name: string; timezone: string; currency: string };
  permissions: Record<string, string[] | null>;
  csrf_token: string;
}
export interface Patient {
  id: string; branch_id: string; card_number: number; last_name: string; first_name: string;
  middle_name: string | null; birth_date: string | null; gender: "male" | "female" | null;
  phone: string; address: string | null; phone2: string | null; email: string | null; notes: string | null;
  last_visit?: string | null; next_visit?: string | null; balance?: number | null; emergency_contact_name: string | null;
  emergency_contact_phone: string | null; archived_at: string | null; version: number; created_at: string;
}
export interface Page<T> { items: T[]; total: number; page: number; page_size: number }
export interface Allergy {
  id: string; substance: string; reaction: string | null; created_at: string;
  retracted_at: string | null; retraction_reason: string | null;
}
export interface Doctor {
  id: string; user_id: string; full_name: string; specialty: string | null; default_duration_min: number;
  buffer_min: number; commission_percent: number; salary: number; per_procedure: number; is_active: boolean; branch_ids: string[];
}
export interface Room { id: string; branch_id: string; name: string; is_active: boolean }
export interface Interval { weekday: number; start_time: string; end_time: string }
export interface Appointment {
  id: string; branch_id: string; patient_id: string; patient_name: string; patient_card: number;
  patient_phone: string; doctor_id: string; doctor_name: string; room_id: string | null; date: string;
  start: string; end: string; status: string; note: string | null; cancel_reason: string | null;
  version: number; next_statuses: string[]; can_reschedule: boolean;
}
export interface Branch { id: string; name: string; address: string | null; phone: string | null; is_active: boolean }
export interface Role { id: string; code: string; name_uz: string; name_ru: string; permissions: string[] }
export interface StaffUser {
  id: string; email: string; full_name: string; is_active: boolean;
  assignments: { role_id: string; branch_id: string | null }[];
}
