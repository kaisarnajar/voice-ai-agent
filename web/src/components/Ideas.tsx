const IDEAS = [
  "Is it warmer in Pune or in London?",
  "Cancel order five six seven eight.",
  "What is in the news today?",
  "Remind me in ten minutes to call the doctor.",
];

export function Ideas() {
  return (
    <div className="ideas">
      <p>Try saying</p>
      <ul className="idea-list">
        {IDEAS.map((idea) => (
          <li key={idea} className="idea">
            “{idea}”
          </li>
        ))}
      </ul>
    </div>
  );
}
