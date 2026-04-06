import { invoke } from "@tauri-apps/api/core";
import { convertFileSrc } from "@tauri-apps/api/core";
import type {
  ListSongsResponse,
  GetArtistResponse,
  OrganizeResponse,
  DeleteResponse,
  AutocueListResponse,
  AutocueCheckResponse,
  AutocueLoadResponse,
  AutocueAnalyzeResponse,
  AutocueSaveResponse,
  CuePoint,
  Sensitivity,
} from "./types";

// Re-export for convenience
export { convertFileSrc };

// Triage commands
export const listSongs = () => invoke<ListSongsResponse>("list_songs");

export const getArtist = (file: string) =>
  invoke<GetArtistResponse>("get_artist", { file });

export const organize = (file: string, genre: string, artist: string) =>
  invoke<OrganizeResponse>("organize", { file, genre, artist });

export const deleteSong = (file: string) =>
  invoke<DeleteResponse>("delete_song", { file });

// Autocue commands
export const autocueList = () =>
  invoke<AutocueListResponse>("autocue_list");

export const autocueCheck = (path: string) =>
  invoke<AutocueCheckResponse>("autocue_check", { path });

export const autocueLoad = (path: string) =>
  invoke<AutocueLoadResponse>("autocue_load", { path });

export const autocueAnalyze = (path: string, sensitivity: Sensitivity) =>
  invoke<AutocueAnalyzeResponse>("autocue_analyze", { path, sensitivity });

export const autocueSave = (path: string, cuePoints: CuePoint[]) =>
  invoke<AutocueSaveResponse>("autocue_save", { path, cue_points: cuePoints });
