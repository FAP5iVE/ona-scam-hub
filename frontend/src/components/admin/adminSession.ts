"use client";

import { useEffect, useState } from "react";
import { sessionEndedEvent } from "@/lib/api/client";

export function useAdminSessionEnded() {
  const [ended, setEnded] = useState(false);
  useEffect(() => {
    const end = () => setEnded(true);
    window.addEventListener(sessionEndedEvent, end);
    return () => window.removeEventListener(sessionEndedEvent, end);
  }, []);
  return ended;
}
