// Connects to the server and agrees on the audio format.

const HELLO = {
  type: "hello",
  version: 1,
  encoding: "pcm16",
  sample_rate: 16000,
  channels: 1,
};

const statusText = document.getElementById("status");
const ws = new WebSocket("/ws");

ws.onopen = () => ws.send(JSON.stringify(HELLO));

ws.onmessage = (event) => {
  const message = JSON.parse(event.data);
  if (message.type === "ready") {
    statusText.textContent = "Connected";
  } else if (message.type === "error") {
    statusText.textContent = `Error: ${message.message}`;
  }
};
