// Triage types
export interface ListSongsResponse {
  ok: boolean;
  songs: string[];
  directory: string;
}

export interface GetArtistResponse {
  ok: boolean;
  artist: string;
  suggested: string;
}

export interface OrganizeResponse {
  ok: boolean;
  new_path: string;
}

export interface DeleteResponse {
  ok: boolean;
}

// Autocue types
export interface SongEntry {
  file: string;
  path: string;
  in_rekordbox: boolean;
  has_cues: boolean;
}

export interface SongGroup {
  folder: string;
  songs: SongEntry[];
}

export interface AutocueListResponse {
  ok: boolean;
  groups: SongGroup[];
}

export interface AutocueCheckResponse {
  ok: boolean;
  in_rekordbox: boolean;
  bpm: number;
}

export interface CuePoint {
  number: number;
  color: string;
  label: string;
  time: number;
  beat_index: number;
  confidence: number;
}

export interface AutocueLoadResponse {
  ok: boolean;
  bpm: number;
  duration: number;
  beat_times: number[];
  cue_points: CuePoint[];
}

export interface AutocueAnalyzeResponse {
  ok: boolean;
  bpm: number;
  duration: number;
  beat_times: number[];
  cue_points: CuePoint[];
}

export interface AutocueSaveResponse {
  ok: boolean;
  error?: string;
}

export type Sensitivity = "low" | "medium" | "high";

export type Tab = "triage" | "autocue";
