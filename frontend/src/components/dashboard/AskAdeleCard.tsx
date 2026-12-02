import { ArrowRight } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { routes } from "../../routes/paths";
import styles from "./AskAdeleCard.module.css";

const suggestionKeys = ["home.dinner", "home.weekend", "home.interview"] as const;

export function AskAdeleCard() {
  const { t } = useTranslation();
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
    <div aria-label={t("home.ask")} className={styles.section}>
      <h2>{t("home.ask")}</h2>

      <form className={styles.form} onSubmit={handleSubmit}>
        <label className={styles.inputWrap}>
          <span className="srOnly">{t("home.askLabel")}</span>
          <input
            onChange={(event) => setDraft(event.target.value)}
            placeholder={t("home.askPlaceholder")}
            value={draft}
          />
          <button aria-label={t("home.ask")} disabled={!draft.trim()} type="submit">
            <ArrowRight aria-hidden="true" size={16} />
          </button>
        </label>
      </form>

      <div className={styles.suggestions}>
        {suggestionKeys.map((key) => (
          <button
            className={styles.suggestionLink}
            key={key}
            onClick={() => ask(t(key))}
            type="button"
          >
            {t(key)}
          </button>
        ))}
      </div>
    </div>
  );
}
