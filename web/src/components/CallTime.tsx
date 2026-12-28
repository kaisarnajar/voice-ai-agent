import { useEffect, useState } from "react";
import { formatCallTime } from "@/lib/callTime";

/** Counts from the moment it appears. */
export function CallTime() {
  const [seconds, setSeconds] = useState(0);

  useEffect(() => {
    const start = performance.now();
    const timer = setInterval(() => {
      setSeconds(Math.floor((performance.now() - start) / 1000));
    }, 1000);
    return () => clearInterval(timer);
  }, []);

  return <p className="call-time">{formatCallTime(seconds)}</p>;
}
