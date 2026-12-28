import assert from "node:assert/strict";
import { test } from "node:test";
import { Speaker, VOICE_RATE } from "../src/lib/speaker.ts";

class StandInAudio {
  pieces: { onended: (() => void) | null }[] = [];
  starts: number[] = [];
  stops: number[] = [];
  volumeChanges: [volume: number, time: number][] = [];
  currentTime = 0;
  outputLatency = 0.05;
  state = "running";
  resumes = 0;
  volumes = 0; // those that are still connected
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
    const connect = () => (this.volumes += 1);
    const disconnect = () => (this.volumes -= 1);
    return { gain, connect, disconnect };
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
  const soundStarts: number[] = [];
  speaker.start(REPLY, VOICE_RATE, {
    onStart: (secondsFromNow) => soundStarts.push(secondsFromNow),
    onEnd: () => ends.push("end"),
  });
  speaker.add(REPLY, SOUND);
  speaker.add(REPLY, SOUND);
  return { speaker, audio, pieces: audio.pieces, ends, soundStarts };
}

test("the start is reported once, with the delay of the headphones", () => {
  const { soundStarts } = startSpeaker();
  assert.deepEqual(soundStarts.map((start) => start.toFixed(2)), ["0.15"]);
});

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
  speaker.start(REPLY + 1, VOICE_RATE, { onStart() {}, onEnd() {} });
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

test("the old volume leaves only after the fade", () => {
  const { speaker, audio, pieces } = startSpeaker();
  speaker.stop();
  pieces[0].onended?.(); // the last one may still be fading out
  assert.equal(audio.volumes, 2);

  pieces[1].onended?.();
  assert.equal(audio.volumes, 1);
});

test("a stop without sound makes no new volume", () => {
  const { speaker, audio, pieces } = startSpeaker();
  pieces[0].onended?.();
  pieces[1].onended?.();
  speaker.stop();
  assert.equal(audio.volumes, 1);
});
