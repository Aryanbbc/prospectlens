export interface Business {
  id?: number;
  osm_id?: string;
  name: string;
  category: string;
  address?: string;
  city: string;
  phone?: string;
  website?: string;
  website_status: 'Website listed' | 'No website listed' | 'Unknown';
  latitude?: number;
  longitude?: number;
  source: string;
}
