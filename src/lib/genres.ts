export interface Genre {
  key: string;
  name: string;
}

export const GENRES: Genre[] = [
  { key: "1", name: "House" },
  { key: "2", name: "Deep House" },
  { key: "3", name: "Bass House" },
  { key: "4", name: "Future House" },
  { key: "5", name: "Melodic House" },
  { key: "6", name: "Progressive House" },
  { key: "7", name: "Tech House" },
  { key: "8", name: "Tropical House" },
  { key: "9", name: "Electro House" },
  { key: "q", name: "Trap" },
  { key: "w", name: "Future Bass" },
  { key: "e", name: "Dubstep" },
  { key: "r", name: "Melodic Dubstep" },
  { key: "t", name: "Trance" },
  { key: "y", name: "Techno" },
  { key: "u", name: "Chill" },
  { key: "i", name: "Drum & Bass" },
  { key: "o", name: "UK Garage" },
  { key: "p", name: "Dance" },
  { key: "a", name: "Dance Pop" },
  { key: "s", name: "Pop" },
  { key: "f", name: "Electronica" },
];

export const GENRE_MAP = new Map(GENRES.map((g) => [g.key, g]));
