const START_DELAY = 0.1; // seconds, so a slightly late piece makes no gap

export class Schedule {
  gaps = 0;
  private nextStart: number | null = null;
  private pieces: { start: number; duration: number }[] = [];

  add(now: number, duration: number) {
    let start = this.nextStart;
    if (start === null) {
      start = now + START_DELAY;
    } else if (start < now) {
      this.gaps += 1;
      start = now + START_DELAY;
    }
    this.nextStart = start + duration;
    this.pieces.push({ start, duration });
    return start;
  }

  countHeardSeconds(now: number) {
    let heardSeconds = 0;
    for (const piece of this.pieces) {
      const secondsSinceStart = Math.max(0, now - piece.start);
      heardSeconds += Math.min(secondsSinceStart, piece.duration);
    }
    return heardSeconds;
  }
}
