/** Physical card sizes. A new game with another size only needs an entry here. */
export type CardFormat = { widthMm: number; heightMm: number; cornerRadiusMm: number };

export const cardFormats = {
  /** One Piece, Pokémon, Naruto, Magic, Lorcana, Dragon Ball. */
  standard: { widthMm: 63, heightMm: 88, cornerRadiusMm: 3 },
  /** Yu-Gi-Oh! and other Japanese-size cards. */
  small: { widthMm: 59, heightMm: 86, cornerRadiusMm: 2 },
} as const satisfies Record<string, CardFormat>;

export type CardFormatKey = keyof typeof cardFormats;
