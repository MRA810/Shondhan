import { useState } from "react";
import { Link } from "react-router-dom";
import { getSummary, updateProfile } from "../../api.js";
import { serverErrors, useApi } from "../../hooks.js";
import { usePrefs } from "../../prefs.jsx";
import { useSession } from "../../session.jsx";
import { Icon, Loaded, Photo, ageText } from "../../components/ui.jsx";

// The family dashboard, kept to the essentials: a match alert, an "add email" card when none is saved,
// one big button to report, and the family's posts. Everything else is in Alerts and each post's page.

function Alert({ a, more }) {
  const { t } = usePrefs();
  const p = a.params || {};
  const title = { match: "alertTitle", verified: "alertVerifiedTitle", officer: "alertOfficerTitle" }[a.kind];
  const body = { match: "alertMatch", verified: "alertVerified", officer: "alertOfficer" }[a.kind];
  return (
    <section className="banner" role="alert">
      <div className="bell"><Icon name="bell" /></div>
      <div className="grow">
        <h2>{t(title)}</h2>
        <p>{t(body, { name: p.name, pct: p.pct, place: p.place })}</p>
        {more > 0 && <p className="small">{t("alertMore", { n: more })}</p>}
      </div>
      <Link className="primary inline" to={a.match_id ? `/matches/${a.match_id}` : "/notifications"}>{t("alertSee")}</Link>
    </section>
  );
}

// Shown only while the family has no email saved. Opens a small form in place; gone once saved.
function EmailCard() {
  const { t } = usePrefs();
  const { setUser } = useSession();
  const [open, setOpen] = useState(false);
  const [email, setEmail] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const save = async (e) => {
    e.preventDefault();
    const v = email.trim();
    if (!/^\S+@\S+\.\S+$/.test(v)) return setErr("e_emailNeeded");
    setBusy(true); setErr("");
    try { setUser(await updateProfile({ email: v })); }
    catch (x) {
      const se = x.code === "validation" ? serverErrors(x.fields) : {};
      setErr(se.email === "err_exists" ? "emailExists" : se.email ? "e_emailNeeded" : "network");
      setBusy(false);
    }
  };
  return (
    <section className="fd-email" aria-labelledby="fd-email-title">
      <span className="fd-email-ico" aria-hidden="true"><Icon name="mail" /></span>
      <div className="grow">
        <h2 id="fd-email-title">{t("fd_emailTitle")}</h2>
        <p>{t("fd_emailText")}</p>
        {open && (
          <form className="fd-email-form" onSubmit={save} noValidate>
            <label className="sr" htmlFor="fd-email-input">{t("email")}</label>
            <input id="fd-email-input" type="email" inputMode="email" autoComplete="email" autoFocus placeholder="name@example.com"
              value={email} onChange={(e) => { setEmail(e.target.value); setErr(""); }}
              aria-invalid={!!err} aria-describedby={err ? "fd-email-err" : undefined} />
            <div className="fd-email-btns">
              <button type="submit" className="primary" disabled={busy}>{busy ? t("loading") : t("save")}</button>
              <button type="button" className="ghost" onClick={() => { setOpen(false); setErr(""); }}>{t("cancel")}</button>
            </div>
            {err && <p className="fielderr" id="fd-email-err" role="alert">{t(err)}</p>}
          </form>
        )}
      </div>
      {!open && <button type="button" className="primary fd-email-btn" onClick={() => setOpen(true)}>+ {t("fd_emailBtn")}</button>}
    </section>
  );
}

function PostCard({ c }) {
  const { t } = usePrefs();
  const found = c.match_count > 0;
  return (
    <li>
      <Link to={`/cases/${c.id}`} className="panel fd-post">
        <Photo kind="case" id={c.photo_id} alt={t("photoAlt", { name: c.person_name })} className="fd-photo" />
        <div className="fd-postbody">
          <h3>{c.person_name}</h3>
          <p className="muted">{[ageText(t, c), c.last_seen_place && t("lastSeen", { place: c.last_seen_place })].filter(Boolean).join(" · ")}</p>
          <span className={found ? "fd-status hit" : "fd-status"}>
            {found ? t("matchesCount", { n: c.match_count }) : t("fd_searching")}
          </span>
        </div>
        <span className="chev" aria-hidden="true">›</span>
      </Link>
    </li>
  );
}

export default function FamilyHome() {
  const { t } = usePrefs();
  const { user } = useSession();
  const q = useApi(getSummary);
  return (
    <Loaded q={q}>{(d) => {
      const full = d.cases.length >= d.max_cases;
      return (
        <div className="fd">
          <div className="hero">
            <h1>{t("hello", { name: user.full_name })}</h1>
            <p className="muted">{t("fd_lead")}</p>
          </div>

          {d.alert && <Alert a={d.alert} more={d.unread_matches - 1} />}
          {!user.email && <EmailCard />}

          {full ? <p className="warn">{t("limit")}</p>
            : <Link to="/cases/new" className="primary hugebtn fd-report">{t("reportBtn")}</Link>}

          <h2 className="fd-title">{t("myCases")}</h2>
          {d.cases.length === 0 ? (
            <div className="panel empty">
              <p className="big">{t("noCases")}</p>
              <p className="muted">{t("noCasesHelp")}</p>
            </div>
          ) : (
            <ul className="fd-posts">{d.cases.map((c) => <PostCard key={c.id} c={c} />)}</ul>
          )}
        </div>
      );
    }}</Loaded>
  );
}
