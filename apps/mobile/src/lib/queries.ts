/** Server data for the screens (D36: TanStack Query). Keys are shared so a change refreshes every screen using it. */
import { type Answers, type InBodyValues, type Schemas, FINISHED } from "@bodyscript/api-client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { File } from "expo-file-system";
import { useEffect } from "react";

import { api } from "./api";
import { useAuth } from "./auth";
import { unwrap } from "./errors";

export const keys = {
  profile: ["profile"] as const,
  options: ["profile", "options"] as const,
  scans: ["scans"] as const,
  scan: (id: string) => ["scans", id] as const,
  progress: ["progress"] as const,
  inbox: ["inbox"] as const,
};

export type Profile = Schemas["ProfileOut"];
export type Scan = Schemas["ScanOut"];
export type ScanSummary = Schemas["ScanSummary"];
export type Progress = Schemas["ProgressOut"];
export type Insight = { code: string; value?: number };

export function useProfile(enabled = true) {
  return useQuery({
    queryKey: keys.profile,
    queryFn: () => unwrap(api.profile.GET("/v1/profile/me")),
    enabled,
  });
}

export function useOptions() {
  return useQuery({
    queryKey: keys.options,
    queryFn: () => unwrap(api.profile.GET("/v1/profile/options")),
    staleTime: Infinity,
  });
}

export function useSaveProfile() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: Schemas["ProfileIn"]) => unwrap(api.profile.PUT("/v1/profile/me", { body })),
    onSuccess: (profile) => client.setQueryData(keys.profile, profile),
  });
}

export function useScans() {
  return useQuery({ queryKey: keys.scans, queryFn: () => unwrap(api.scan.GET("/v1/scans")) });
}

/** Polls every 2 s while the pipeline works, then every 5 s if it takes longer (a full queue); stops once the scan waits for the user or is finished. */
export function useScan(id: string) {
  const client = useQueryClient();
  const query = useQuery({
    queryKey: keys.scan(id),
    queryFn: () => unwrap(api.scan.GET("/v1/scans/{scan_id}", { params: { path: { scan_id: id } } })),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status && (FINISHED.includes(status) || status === "needs_confirmation" || status === "expired")
        ? false
        : query.state.dataUpdateCount < 20
          ? 2000
          : 5000;
    },
  });

  // when a scan moves on, the screens that summarise it (home list, progress, inbox) are out of date
  const status = query.data?.status;
  useEffect(() => {
    if (!status) return;
    void client.invalidateQueries({ queryKey: keys.scans, exact: true });
    if (status === "completed") {
      void client.invalidateQueries({ queryKey: keys.progress });
      void client.invalidateQueries({ queryKey: keys.inbox });
    }
  }, [client, status]);
  return query;
}

/** The newest scan that finished with results, for the plan and home screens. */
export function useLatestResult() {
  const scans = useScans();
  const latest = scans.data?.find((scan) => scan.status === "completed");
  const scan = useQuery({
    queryKey: keys.scan(latest?.id ?? "none"),
    queryFn: () => unwrap(api.scan.GET("/v1/scans/{scan_id}", { params: { path: { scan_id: latest!.id } } })),
    enabled: !!latest,
  });
  return { scans, scan: scan.data, isLoading: scans.isLoading || (!!latest && scan.isLoading) };
}

export type PickedFile = { uri: string; name: string; mimeType: string };

export function useUploadScan() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async ({ file, answers, aiPlan }: { file: PickedFile; answers: Answers; aiPlan: boolean }) => {
      const form = new FormData();
      // Expo's fetch reads file parts through bytes(); the old { uri, name, type } shape is not supported.
      // Our own object keeps the user's file name, which the scan screen shows.
      const source = new File(file.uri);
      form.append("file", { name: file.name, type: file.mimeType, bytes: () => source.bytes() } as unknown as Blob);
      form.append("answers", JSON.stringify(answers));
      form.append("ai_plan", String(aiPlan));
      return unwrap(
        api.scan.POST("/v1/scans", {
          body: form as unknown as Schemas["Body_upload_scan_v1_scans_post"],
          bodySerializer: (body) => body as unknown as FormData,
        }),
      );
    },
    onSuccess: (scan) => {
      client.setQueryData(keys.scan(scan.id), scan);
      void client.invalidateQueries({ queryKey: keys.scans, exact: true });
    },
  });
}

/** Values typed in by hand: no sheet to read, so the plan starts right away. */
export function useEnterValues() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ values, answers, aiPlan }: { values: Record<string, unknown>; answers: Answers; aiPlan: boolean }) =>
      unwrap(
        api.scan.POST("/v1/scans/manual", {
          body: { values, answers: answers as Record<string, unknown>, ai_plan: aiPlan },
        }),
      ),
    onSuccess: (scan) => {
      client.setQueryData(keys.scan(scan.id), scan);
      void client.invalidateQueries({ queryKey: keys.scans, exact: true });
    },
  });
}

export function useConfirmScan(id: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (values: InBodyValues) =>
      unwrap(
        api.scan.POST("/v1/scans/{scan_id}/confirm", {
          params: { path: { scan_id: id } },
          body: { values: values as Record<string, unknown> },
        }),
      ),
    onSuccess: (scan) => client.setQueryData(keys.scan(id), scan),
  });
}

export function useDeleteScan(id: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => unwrap(api.scan.DELETE("/v1/scans/{scan_id}", { params: { path: { scan_id: id } } })),
    onSuccess: () => {
      // gone from the list at once, so the home screen never asks for a scan that no longer exists
      client.setQueryData(keys.scans, (scans: ScanSummary[] | undefined) => scans?.filter((scan) => scan.id !== id));
      void client.invalidateQueries({ queryKey: keys.scans, exact: true });
      void client.invalidateQueries({ queryKey: keys.progress });
    },
  });
}

/** Deletes the account and everything stored about the user, then signs this phone out. */
export function useDeleteAccount() {
  return useMutation({
    mutationFn: () => unwrap(api.profile.DELETE("/v1/profile/me/account")),
    onSuccess: () => useAuth.getState().signOut(),
  });
}

export function useProgress() {
  return useQuery({ queryKey: keys.progress, queryFn: () => unwrap(api.progress.GET("/v1/progress/me")) });
}

export function useInbox() {
  return useQuery({
    queryKey: keys.inbox,
    queryFn: () => unwrap(api.notification.GET("/v1/notifications")),
    refetchInterval: 60_000,
  });
}

export function useMarkAllRead() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => unwrap(api.notification.POST("/v1/notifications/read-all")),
    // clear the badge but keep this visit's unread dots; the next refetch shows them as read
    onSuccess: () =>
      client.setQueryData(keys.inbox, (inbox: Schemas["Inbox"] | undefined) => inbox && { ...inbox, unread: 0 }),
  });
}
