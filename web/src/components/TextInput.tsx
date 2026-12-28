import { useState, type FormEvent } from "react";

const LONGEST_TEXT = 500; // characters, as in server/call/messages.py

type TextInputProps = {
  onType: () => void;
  onSend: (text: string) => void;
};

export function TextInput({ onType, onSend }: TextInputProps) {
  const [text, setText] = useState("");

  function send(event: FormEvent) {
    event.preventDefault();
    if (!text.trim()) return;
    onSend(text);
    setText("");
  }

  return (
    <form className="text-input" onSubmit={send}>
      <input
        aria-label="Type instead of talking"
        placeholder="Or type here"
        value={text}
        maxLength={LONGEST_TEXT}
        autoComplete="off"
        onInput={onType} // the server does not get the text yet
        onChange={(event) => setText(event.target.value)}
      />
      <button type="submit" className="quiet">
        Send
      </button>
    </form>
  );
}
