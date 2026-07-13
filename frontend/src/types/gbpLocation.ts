/**
 * Mirrors the backend's GBP location response shape (backend/app/schemas/gbp.py)
 * as returned by GET/PUT /gbp/locations/*. Keep in sync with any changes made
 * there.
 */

export type GbpVerificationStatus =
  | "unverified"
  | "pending"
  | "verified"
  | "suspended";

export type GbpSyncStatus =
  | "not_connected"
  | "connected"
  | "syncing"
  | "error";

export interface GbpLocation {
  id: number;
  client_business_id: number;
  google_location_id: string;
  google_account_id: string;
  place_id: string | null;
  business_name: string;
  primary_category: string;
  additional_categories: string[];
  verification_status: GbpVerificationStatus;
  is_primary: boolean;
  sync_status: GbpSyncStatus;
  last_synced_at: string | null;
}
