import { Business } from '../types/business';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || 'http://localhost:8000';

export async function searchBusinesses(
  city: string,
  category: string,
  limit: number = 50
): Promise<Business[]> {
  const params = new URLSearchParams({
    city,
    category,
    limit: limit.toString(),
  });

  const response = await fetch(`${API_BASE_URL}/api/v1/discovery/search?${params}`);

  if (!response.ok) {
    throw new Error(`Failed to fetch businesses: ${response.statusText}`);
  }

  return response.json();
}
