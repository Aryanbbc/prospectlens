export enum WebsiteAuditStatus {
  COMPLETED = 'completed',
  FAILED = 'failed',
  BLOCKED = 'blocked',
}

export interface WebsiteAuditResult {
  id: number;
  lead_id: number;
  requested_url: string;
  status: WebsiteAuditStatus;
  error_category?: string | null;
  http_status?: number | null;
  is_reachable: boolean;
  response_time_ms?: number | null;
  response_size_bytes?: number | null;
  content_type?: string | null;
  is_https: boolean;
  tls_verification_status?: boolean | null;
  page_title?: string | null;
  meta_description?: string | null;
  has_viewport_tag: boolean;
  tel_link_count: number;
  mailto_link_count: number;
  image_count: number;
  images_with_alt_count: number;
  created_at: string; // ISO datetime string
}
