"use client";

import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import type { Reading } from "../use-scan";
import { OnDeviceNumberReader } from "./number-reader";

/** Numbers read from the front, once per photo. Undefined data means still reading. */
export function useCardNumbers(front: Reading | undefined) {
  const [reader] = useState(() => new OnDeviceNumberReader());
  useEffect(() => () => reader.close(), [reader]);
  return useQuery({
    // The outline decides which part of the photo is read.
    queryKey: ["card-numbers", front?.photoId, front?.quad],
    queryFn: () => reader.read(front!.card, front!.format),
    enabled: front !== undefined,
    staleTime: Infinity,
    gcTime: 0,
    retry: false,
  });
}
