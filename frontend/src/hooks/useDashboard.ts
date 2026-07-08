import { useQuery } from "@tanstack/react-query";

import { api } from "../lib/api";

export interface DashboardSummary {
  total_repositories: number;
  public_repositories: number;
  private_repositories: number;
  archived_repositories: number;
  empty_repositories: number;
  forked_repositories: number;
  total_stars: number;
  total_forks: number;
  total_open_issues: number;
  top_languages: { language: string; bytes: number }[];
}

export function useDashboardSummary() {
  return useQuery<DashboardSummary>({
    queryKey: ["dashboard-summary"],
    queryFn: async () => (await api.get("/dashboard/summary")).data,
  });
}
