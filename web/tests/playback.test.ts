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

  const PIECE_SIZE = 1921; // an odd number, so it cuts samples in half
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
  assert.equal(schedule.add(10, 1), 10.1);
  assert.equal(schedule.add(10.5, 1), 11.1);
  assert.equal(schedule.add(13, 1), 13.1);
  assert.equal(schedule.add(13.2, 1), 14.1);
  assert.equal(schedule.gaps, 1);
});

test("silence between two pieces does not count as heard", () => {
  const schedule = new Schedule();
  schedule.add(0, 1); // plays from 0.1 to 1.1
  schedule.add(6.1, 0.5); // 5 seconds late, plays from 6.2 to 6.7
  assert.equal(schedule.countHeardSeconds(10).toFixed(2), "1.50");
});

test("only the played part of a piece counts as heard", () => {
  const schedule = new Schedule();
  assert.equal(schedule.countHeardSeconds(5), 0);

  schedule.add(0, 1);
  schedule.add(0, 1);
  assert.equal(schedule.countHeardSeconds(0.05), 0);
  assert.equal(schedule.countHeardSeconds(0.5).toFixed(2), "0.40");
  assert.equal(schedule.countHeardSeconds(1.5).toFixed(2), "1.40");
});

class StandInAudio {
  pieces: { onended: (() => void) | null }[] = [];
  starts: number[] = [];
  stops: number[] = [];
  volumeChanges: [volume: number, time: number][] = [];
  currentTime = 0;
  state = "running";
  resumes = 0;
  createAnalyser = () => ({
    fftSize: 2048,
    connect() {},
    getFloatTimeDomainData: (samples: Float32Array) => samples.fill(0.1),
  });
  createBuffer = () => ({ duration: 0.1, copyToChannel() {} });
  createGain() {
    const change = (volume: number, time: number) =>
      this.volumeChanges.push([volume, time]);
    const gain = { setValueAtTime: change, linearRampToValueAtTime: change };
    return { gain, connect() {} };
  }
  createBufferSource() {
    const start = (time: number) => this.starts.push(time);
    const stop = (time: number) => this.stops.push(time);
    const piece = { onended: null, connect() {}, start, stop };
    this.pieces.push(piece);
    return piece;
  }
  suspend() {
    this.state = "suspended";
  }
  resume() {
    this.resumes += 1;
    this.state = "running";
  }
  close() {
    assert.equal(this.resumes, 0, "a browser reports an error for this");
    this.state = "closed";
  }
  wait(seconds: number) {
    if (this.state === "running") this.currentTime += seconds;
  }
}

const REPLY = 2;
const OLD_REPLY = 1;
const SOUND = new ArrayBuffer(200);

function startSpeaker() {
  const audio = new StandInAudio();
  Object.assign(globalThis, { AudioContext: function () { return audio; } });
  const speaker = new Speaker();
  const ends: string[] = [];
  speaker.start(REPLY, VOICE_RATE, () => ends.push("end"));
  speaker.add(REPLY, SOUND);
  speaker.add(REPLY, SOUND);
  return { speaker, audio, pieces: audio.pieces, ends };
}

test("the end is reported after the last sound, and only once", () => {
  const { speaker, pieces, ends } = startSpeaker();
  pieces[0].onended?.();
  speaker.finish(REPLY); // one piece is still playing
  assert.deepEqual(ends, []);

  pieces[1].onended?.();
  assert.deepEqual(ends, ["end"]);
});

test("a pause in the sound is not the end", () => {
  const { speaker, pieces, ends } = startSpeaker();
  pieces[0].onended?.();
  pieces[1].onended?.();
  assert.deepEqual(ends, []);

  speaker.finish(REPLY);
  assert.deepEqual(ends, ["end"]);
});

test("a stopped answer has no end", () => {
  const { speaker, pieces, ends } = startSpeaker();
  speaker.stop();
  speaker.finish(REPLY);
  pieces[1].onended?.();
  assert.deepEqual(ends, []);
});

test("late sound from an old answer is not played", () => {
  const { speaker, pieces } = startSpeaker();
  speaker.add(OLD_REPLY, SOUND);
  assert.equal(pieces.length, 2);

  speaker.add(REPLY, SOUND);
  assert.equal(pieces.length, 3);
});

test("sound that arrives after a stop is not played", () => {
  const { speaker, pieces } = startSpeaker();
  speaker.stop();
  speaker.add(REPLY, SOUND);
  assert.equal(pieces.length, 2);
});

test("the end of an old answer does not end the new one", () => {
  const { speaker, pieces, ends } = startSpeaker();
  speaker.finish(OLD_REPLY);
  pieces[0].onended?.();
  pieces[1].onended?.();
  assert.deepEqual(ends, []);

  speaker.finish(REPLY);
  assert.deepEqual(ends, ["end"]);
});

test("sound that arrives during a pause plays right after the rest", () => {
  const { speaker, audio } = startSpeaker();
  audio.wait(0.15);
  speaker.pause();
  audio.wait(5);
  speaker.add(REPLY, SOUND);
  speaker.resume();
  audio.wait(0.05);
  speaker.add(REPLY, SOUND);

  const starts = audio.starts.map((start) => start.toFixed(1));
  assert.deepEqual(starts, ["0.1", "0.2", "0.3", "0.4"]);
});

test("an answer that is complete during a pause ends only after its sound", () => {
  const { speaker, pieces, ends } = startSpeaker();
  speaker.pause();
  speaker.finish(REPLY);
  assert.deepEqual(ends, []);

  speaker.resume();
  pieces[0].onended?.();
  pieces[1].onended?.();
  assert.deepEqual(ends, ["end"]);
});

test("a stop ends the pause", () => {
  const { speaker, audio } = startSpeaker();
  speaker.pause();
  assert.equal(audio.state, "suspended");

  speaker.stop();
  assert.equal(audio.state, "running");
});

test("a new answer ends the pause", () => {
  const { speaker, audio } = startSpeaker();
  speaker.pause();
  speaker.start(REPLY + 1, VOICE_RATE, () => {});
  assert.equal(audio.state, "running");
});

test("a paused voice is silent on the screen", () => {
  const { speaker } = startSpeaker();
  assert.ok(speaker.readLoudness() > 0);

  speaker.pause();
  assert.equal(speaker.readLoudness(), 0);
});

test("the player can close during a pause", () => {
  const { speaker, audio } = startSpeaker();
  speaker.pause();
  audio.resumes = 0;
  speaker.close();
  assert.equal(audio.state, "closed");
});

test("a stop fades the voice out and reports what was heard", () => {
  const { speaker, audio } = startSpeaker();
  audio.volumeChanges = [];
  audio.wait(0.25);

  assert.equal(speaker.stop().toFixed(2), "0.15");
  assert.deepEqual(audio.volumeChanges, [[1, 0.25], [0, 0.28]]);
  assert.deepEqual(audio.stops, [0.28, 0.28]);
});

test("a stop during a pause is immediate, and the pause is not heard", () => {
  const { speaker, audio } = startSpeaker();
  audio.wait(0.25);
  speaker.pause();
  audio.wait(5);

  assert.equal(speaker.stop().toFixed(2), "0.15");
  assert.deepEqual(audio.stops, [0.25, 0.25]);
});

test("a second stop has nothing left to report", () => {
  const { speaker, audio } = startSpeaker();
  audio.wait(0.25);
  speaker.stop();
  assert.equal(speaker.stop(), 0);
});
