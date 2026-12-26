import assert from "node:assert/strict";
import { test } from "node:test";
import {
  SampleReader,
  Schedule,
  Speaker,
  toDecimals,
  VOICE_RATE,
} from "../src/lib/playback.ts";

test("whole numbers become decimals between -1 and 1", () => {
  const sound = new Int16Array([0, 16384, -16384, -32768]).buffer;

  assert.deepEqual([...toDecimals(sound)], [0, 0.5, -0.5, -1]);
});

test("the loudest sample stays below 1", () => {
  const [loudest] = toDecimals(new Int16Array([32767]).buffer);

  assert.ok(loudest > 0.999 && loudest < 1);
});

/** One second of a steady tone, as 16-bit sound. */
function makeTone() {
  const samples = new Int16Array(VOICE_RATE);
  for (let i = 0; i < samples.length; i++) {
    samples[i] = Math.sin((2 * Math.PI * 440 * i) / VOICE_RATE) * 10000;
  }
  return samples.buffer;
}

test("a tone cut into odd pieces comes out the same, without gaps", () => {
  const tone = makeTone();
  const reader = new SampleReader();
  const schedule = new Schedule();
  const played: number[] = [];
  let previousEnd: number | null = null;

  const PIECE_SIZE = 1921; // bytes, an odd number
  for (let from = 0; from < tone.byteLength; from += PIECE_SIZE) {
    const samples = reader.read(tone.slice(from, from + PIECE_SIZE));
    const duration = samples.length / VOICE_RATE;
    const start = schedule.add(0, duration);
    if (previousEnd !== null) assert.equal(start, previousEnd);
    previousEnd = start + duration;
    played.push(...samples);
  }

  assert.deepEqual(played, [...toDecimals(tone)]);
  assert.equal(schedule.gaps, 0);
});

test("half a sample waits for its other half", () => {
  const reader = new SampleReader();
  const bytes = new Uint8Array(new Int16Array([16384]).buffer);
  assert.equal(reader.read(bytes.slice(0, 1).buffer).length, 0);
  assert.deepEqual([...reader.read(bytes.slice(1).buffer)], [0.5]);
});

test("a late piece is counted, and the voice continues after it", () => {
  const schedule = new Schedule();
  assert.equal(schedule.add(10, 1), 10.1); // the small delay at the start
  assert.equal(schedule.add(10.5, 1), 11.1); // in time
  assert.equal(schedule.add(13, 1), 13.1); // too late: 12.1 has passed
  assert.equal(schedule.add(13.2, 1), 14.1);
  assert.equal(schedule.gaps, 1);
});

/** Plays the browser's sound system. The test decides when a piece has ended. */
class StandInAudio {
  pieces: { onended: (() => void) | null }[] = [];
  currentTime = 0;
  createAnalyser = () => ({ fftSize: 2048, connect() {} });
  createBuffer = () => ({ duration: 0.1, copyToChannel() {} });
  createBufferSource() {
    const piece = { onended: null, connect() {}, start() {}, stop() {} };
    this.pieces.push(piece);
    return piece;
  }
}

function startSpeaker() {
  const audio = new StandInAudio();
  Object.assign(globalThis, { AudioContext: function () { return audio; } });
  const speaker = new Speaker();
  const ends: string[] = [];
  speaker.start(VOICE_RATE, () => ends.push("end"));
  speaker.add(new ArrayBuffer(200));
  speaker.add(new ArrayBuffer(200));
  return { speaker, pieces: audio.pieces, ends };
}

test("the end is reported after the last sound, and only once", () => {
  const { speaker, pieces, ends } = startSpeaker();
  pieces[0].onended?.();
  speaker.finish(); // everything has arrived, but one piece is still playing
  assert.deepEqual(ends, []);

  pieces[1].onended?.();
  assert.deepEqual(ends, ["end"]);
});

test("a pause in the sound is not the end", () => {
  const { speaker, pieces, ends } = startSpeaker();
  pieces[0].onended?.();
  pieces[1].onended?.(); // the next piece is late
  assert.deepEqual(ends, []);

  speaker.finish();
  assert.deepEqual(ends, ["end"]);
});

test("a stopped answer has no end", () => {
  const { speaker, pieces, ends } = startSpeaker();
  speaker.stop();
  speaker.finish();
  pieces[1].onended?.();
  assert.deepEqual(ends, []);
});
