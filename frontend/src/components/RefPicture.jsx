import { usePrefs } from "../prefs.jsx";

// Example pictures shown beside the photo pickers. Drawn on purpose with no face and no writing,
// so they show only the kind of picture wanted, never a real person or a real card.

const Head = ({ side }) => (
  <>
    <circle cx="50" cy="40" r="20" />
    {side && <path d="M68 36 76 45 68 47z" />}
  </>
);
const Body = ({ side }) => (
  <path d={side ? "M30 140c0-34 8-56 22-56s20 22 20 56z" : "M12 140c0-36 16-56 38-56s38 20 38 56z"} />
);

function Pose({ side, flip, label }) {
  return (
    <div className="refpose">
      <svg viewBox="0 0 100 140" aria-hidden="true">
        <g className="refshape" transform={flip ? "translate(100 0) scale(-1 1)" : undefined}>
          <Head side={side} /><rect x={side ? 44 : 42} y="58" width="14" height="30" rx="4" /><Body side={side} />
        </g>
      </svg>
      <span>{label}</span>
    </div>
  );
}

function PersonRef() {
  const { t } = usePrefs();
  return (
    <div className="refposes">
      <Pose label={t("rf_front")} />
      <Pose side flip label={t("rf_left")} />
      <Pose side label={t("rf_right")} />
    </div>
  );
}

function IdCardRef() {
  return (
    <svg className="refcard" viewBox="0 0 320 200" aria-hidden="true">
      <rect className="refcard-bg" x="4" y="4" width="312" height="192" rx="16" />
      <rect className="refcard-band" x="4" y="4" width="312" height="38" rx="16" />
      <rect className="refcard-band" x="4" y="26" width="312" height="16" />
      <rect className="refline" x="70" y="17" width="180" height="10" rx="5" />
      <rect className="refcard-photo" x="22" y="58" width="84" height="104" rx="8" />
      <g className="refshape">
        <circle cx="64" cy="94" r="18" />
        <path d="M32 162c0-26 14-40 32-40s32 14 32 40z" />
      </g>
      {[62, 86, 110, 134].map((y, i) => (
        <g key={y}>
          <rect className="refline dim" x="124" y={y} width="44" height="8" rx="4" />
          <rect className="refline" x="176" y={y} width={[120, 96, 110, 80][i]} height="8" rx="4" />
        </g>
      ))}
      <g className="refline">
        {[0, 6, 10, 18, 22, 30, 36, 40, 48, 52, 58, 66, 70, 78, 84, 90, 96, 102, 108, 116, 122, 128, 134, 140, 148, 154, 160, 168].map((x, i) => (
          <rect key={x} x={124 + x} y="156" width={i % 3 ? 3 : 5} height="24" />
        ))}
      </g>
    </svg>
  );
}

export default function RefPicture({ kind }) {
  const { t } = usePrefs();
  const person = kind === "person";
  return (
    <figure className="refpic" role="img" aria-label={t(person ? "rf_personAlt" : "rf_idAlt")}>
      <p className="reftitle">{t("rf_example")}</p>
      {person ? <PersonRef /> : <IdCardRef />}
      <figcaption>{t(person ? "rf_personTip" : "rf_idTip")}</figcaption>
    </figure>
  );
}
