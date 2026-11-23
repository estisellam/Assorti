import { ArrowRight } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";

import { routes } from "../../routes/paths";
import styles from "./AskAdeleCard.module.css";

const suggestions = ["Dinner on Friday", "A weekend away", "Job interview"];

export function AskAdeleCard() {
  const navigate = useNavigate();
  const [draft, setDraft] = useState("");

  function ask(prompt: string): void {
    const message = prompt.trim();
    if (!message) {
      return;
    }
    navigate(routes.stylist, { state: { prefill: message } });
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    ask(draft);
  }

  return (
    <div aria-label="Ask Adèle" className={styles.section}>
      <h2>Ask Adèle</h2>

      <form className={styles.form} onSubmit={handleSubmit}>
        <label className={styles.inputWrap}>
          <span className="srOnly">What should I wear to...</span>
          <input
            onChange={(event) => setDraft(event.target.value)}
            placeholder="What should I wear to..."
            value={draft}
          />
          <button aria-label="Ask Adèle" disabled={!draft.trim()} type="submit">
            <ArrowRight aria-hidden="true" size={16} />
          </button>
        </label>
      </form>

      <div className={styles.suggestions}>
        {suggestions.map((suggestion) => (
          <button
            className={styles.suggestionLink}
            key={suggestion}
            onClick={() => ask(suggestion)}
            type="button"
          >
            {suggestion}
          </button>
        ))}
      </div>
    </div>
  );
}
