import type { APIRequestContext } from "@playwright/test";

const API_URL = process.env.API_URL || "http://localhost:8080/api/v1";

export async function checkHealth(request: APIRequestContext) {
  const response = await request.get(`${API_URL}/health`);
  return response.json();
}
