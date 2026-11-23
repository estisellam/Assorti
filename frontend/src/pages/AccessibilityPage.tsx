import { Link } from "react-router-dom";

import { routes } from "../routes/paths";
import styles from "./AccessibilityPage.module.css";

const LAST_REVIEWED = "23 November 2026";
const ACCESSIBILITY_EMAIL = "accessibility@example.com";

export function AccessibilityPage() {
  return (
    <main className={styles.page}>
      <div className={styles.panel}>
        <h1 className={styles.title}>Accessibility statement</h1>
        <p className={styles.meta}>Last reviewed {LAST_REVIEWED}</p>

        <section aria-labelledby="a11y-conformance">
          <h2 id="a11y-conformance">Conformance target</h2>
          <p>
            Assortie aims to conform to{" "}
            <abbr title="Web Content Accessibility Guidelines">WCAG</abbr> 2.1 level AA, and to
            Israeli Standard IS 5568.
          </p>
        </section>

        <section aria-labelledby="a11y-checked">
          <h2 id="a11y-checked">What we checked</h2>
          <ul>
            <li>Color contrast for text, controls, and focus indicators.</li>
            <li>Keyboard focus order and a visible focus style on every interactive element.</li>
            <li>Touch target sizing (44 × 44 px minimum).</li>
            <li>Landmarks, heading order, and a skip-to-content link.</li>
            <li>Form labels, error messages, and image alt text.</li>
            <li>Respect for reduced-motion preferences.</li>
          </ul>
        </section>

        <section aria-labelledby="a11y-limitations">
          <h2 id="a11y-limitations">Known limitations</h2>
          <p>
            Assortie is in closed beta. Some newer screens (the calendar, outfit review flow) have
            not yet had a full manual accessibility pass with assistive technology. We do not use
            accessibility overlay widgets.
          </p>
        </section>

        <section aria-labelledby="a11y-contact">
          <h2 id="a11y-contact">Contact us</h2>
          <p>
            If you run into an accessibility barrier, email{" "}
            <a href={`mailto:${ACCESSIBILITY_EMAIL}`}>{ACCESSIBILITY_EMAIL}</a>.
          </p>
        </section>

        <Link className={styles.back} to={routes.dashboard}>
          Back to Assortie
        </Link>
      </div>
    </main>
  );
}
