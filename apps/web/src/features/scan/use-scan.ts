"use client";

import { useCallback, useEffect, useReducer, useRef, useState } from "react";
import { InspectionClient } from "./inspection-client";
import type { Pixels, Requests } from "./protocol";
import { cardFormats, type CardFormatKey } from "./vision/card-format";
import type { Borders, Side } from "./vision/centering";
import { scaleQuad, type Quad } from "./vision/geometry";
import { Raster } from "./vision/raster";
import type { CardSide } from "./vision/standards";

export type Reading = NonNullable<Requests["inspect"]["output"]> & {
  /** The same for every measurement of one photo. */
  photoId: number;
};

/** A smaller copy for the screen; the worker keeps the original. */
export type ScreenPhoto = { image: Raster; scale: number };

export type SideState =
  | { status: "empty" }
  | { status: "working" }
  | { status: "unreadable" }
  /** The person sets the corners, starting from the ones given. */
  | { status: "outline"; photo: ScreenPhoto; quad: Quad; found: boolean }
  | { status: "done"; photo: ScreenPhoto; reading: Reading; moved: Partial<Borders> };

type Action =
  | { type: "set"; side: CardSide; state: SideState }
  | { type: "move"; side: CardSide; border: Side; widthMm: number };

type State = Record<CardSide, SideState>;

function reduce(state: State, action: Action): State {
  if (action.type === "set") return { ...state, [action.side]: action.state };
  const current = state[action.side];
  if (current.status !== "done") return state;
  const moved = { ...current.moved, [action.border]: action.widthMm };
  return { ...state, [action.side]: { ...current, moved } };
}

const SCREEN_SIZE = 1600;

export function useScan() {
  const [format, setFormat] = useState<CardFormatKey>("standard");
  const formatNow = useRef(format);
  const [state, dispatch] = useReducer(reduce, {
    front: { status: "empty" },
    back: { status: "empty" },
  });
  const client = useRef<InspectionClient | null>(null);
  /** Counts photos per side, so a slow answer cannot replace a newer photo. */
  const turn = useRef<Record<CardSide, number>>({ front: 0, back: 0 });

  useEffect(() => {
    const created = new InspectionClient();
    client.current = created;
    return () => {
      client.current = null;
      created.close();
    };
  }, []);

  const inspect = useCallback(async (side: CardSide, photo: ScreenPhoto, corners?: Quad) => {
    const mine = turn.current[side];
    let format: CardFormatKey;
    let reading: Requests["inspect"]["output"];
    do {
      format = formatNow.current;
      reading = await client.current!.request("inspect", { side, format, corners });
      if (mine !== turn.current[side]) return;
      // Another size was chosen meanwhile, so these millimetres are of the wrong card.
    } while (format !== formatNow.current);
    dispatch({
      type: "set",
      side,
      state: reading
        ? { status: "done", photo, reading: { ...reading, photoId: mine }, moved: {} }
        : { status: "outline", photo, quad: defaultOutline(photo, format), found: false },
    });
  }, []);

  const add = useCallback(
    async (side: CardSide, read: () => Promise<Pixels>) => {
      const mine = ++turn.current[side];
      dispatch({ type: "set", side, state: { status: "working" } });
      try {
        const pixels = await read();
        if (mine !== turn.current[side]) return;
        const photo = new Raster(pixels.width, pixels.height, pixels.data).fitWithin(SCREEN_SIZE);
        // Transferring empties the array, so a photo used on screen as is must be copied.
        const data = photo.scale === 1 ? pixels.data.slice() : pixels.data;
        await client.current!.request(
          "load",
          { side, photo: { width: pixels.width, height: pixels.height, data } },
          [data.buffer],
        );
        if (mine === turn.current[side]) await inspect(side, photo);
      } catch {
        if (mine === turn.current[side]) {
          dispatch({ type: "set", side, state: { status: "unreadable" } });
        }
      }
    },
    [inspect],
  );

  const setOutline = useCallback(
    async (side: CardSide, photo: ScreenPhoto, corners: Quad) => {
      dispatch({ type: "set", side, state: { status: "working" } });
      try {
        await inspect(side, photo, corners);
      } catch {
        dispatch({ type: "set", side, state: { status: "unreadable" } });
      }
    },
    [inspect],
  );

  /** The size changes every millimetre, so both sides are measured again. */
  const changeFormat = (next: CardFormatKey) => {
    formatNow.current = next;
    setFormat(next);
    for (const side of ["front", "back"] as const) {
      const current = state[side];
      if (current.status === "done") void setOutline(side, current.photo, current.reading.quad);
    }
  };

  const editOutline = useCallback((side: CardSide, photo: ScreenPhoto, quad: Quad) => {
    dispatch({ type: "set", side, state: { status: "outline", photo, quad, found: true } });
  }, []);

  const moveBorder = useCallback((side: CardSide, border: Side, widthMm: number) => {
    dispatch({ type: "move", side, border, widthMm });
  }, []);

  const readPhoto = useCallback(
    (side: CardSide) => client.current!.request("encode", { side }),
    [],
  );

  const clear = useCallback((side: CardSide) => {
    turn.current[side]++;
    void client.current?.request("forget", { side }).catch(() => undefined);
    dispatch({ type: "set", side, state: { status: "empty" } });
  }, []);

  return {
    state,
    format,
    changeFormat,
    client,
    add,
    setOutline,
    editOutline,
    moveBorder,
    readPhoto,
    clear,
  };
}

/** A card-shaped starting point in the middle, in the coordinates of the original photo. */
function defaultOutline({ image, scale }: ScreenPhoto, format: CardFormatKey): Quad {
  const { widthMm, heightMm } = cardFormats[format];
  const ratio = widthMm / heightMm;
  const height = Math.min(image.height * 0.7, (image.width * 0.7) / ratio);
  const width = height * ratio;
  const left = (image.width - width) / 2;
  const top = (image.height - height) / 2;
  const quad: Quad = [
    { x: left, y: top },
    { x: left + width, y: top },
    { x: left + width, y: top + height },
    { x: left, y: top + height },
  ];
  return scaleQuad(quad, 1 / scale);
}
