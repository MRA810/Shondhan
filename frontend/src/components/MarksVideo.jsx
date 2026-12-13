import { useEffect, useRef, useState } from "react";
import { usePrefs } from "../prefs.jsx";

const SEEN_KEY = "shondhan_marks_video_seen";
const LOCK_SECONDS = 10;
const wasSeen = () => { try { return localStorage.getItem(SEEN_KEY) === "1"; } catch { return false; } };
const markSeen = () => { try { localStorage.setItem(SEEN_KEY, "1"); } catch { /* private mode */ } };

// How-to clip for the body marks page. It opens by itself the first time and cannot be skipped for the first
// 10 seconds. After that it stays closed, and the button opens it again (then it closes at any time).
export default function MarksVideo() {
  const { t } = usePrefs();
  const [seen, setSeen] = useState(wasSeen);
  const [open, setOpen] = useState(!seen);
  const close = () => { markSeen(); setSeen(true); setOpen(false); };
  return (
    <>
      <button type="button" className="helpvideo-open" onClick={() => setOpen(true)}>
        <span className="helpvideo-thumb" aria-hidden="true"><span>▶</span></span>
        <span><strong>{t("mk_videoOpen")}</strong><small>{t("mk_videoInfo")}</small></span>
      </button>
      {open && <VideoPopup lock={seen ? 0 : LOCK_SECONDS} onClose={close} />}
    </>
  );
}

function VideoPopup({ lock, onClose }) {
  const { t } = usePrefs();
  const dialog = useRef(null);
  const video = useRef(null);
  const [left, setLeft] = useState(lock); // seconds until it can be skipped
  const [paused, setPaused] = useState(false);
  const [ended, setEnded] = useState(false);
  const [failed, setFailed] = useState(false); // a video that cannot play unlocks at once
  const canClose = left <= 0 || failed;

  const play = () => video.current?.play().catch((e) => { if (e.name === "NotAllowedError") setPaused(true); });
  useEffect(() => {
    if (!dialog.current.open) dialog.current.showModal();
    play(); // muted, so browsers allow it; if one refuses, the play button is shown
    const { overflow } = document.body.style;
    document.body.style.overflow = "hidden";
    const until = Date.now() + lock * 1000;
    const timer = setInterval(() => {
      const s = Math.max(0, Math.ceil((until - Date.now()) / 1000));
      setLeft(s);
      if (!s) clearInterval(timer);
    }, 250);
    return () => { clearInterval(timer); document.body.style.overflow = overflow; };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <dialog ref={dialog} className="videopop" aria-labelledby="marks-video-title"
      onCancel={(e) => { if (!canClose) e.preventDefault(); }}
      onClose={() => { if (canClose) onClose(); else dialog.current?.showModal(); /* some browsers force-close on a second Esc */ }}>
      <h2 id="marks-video-title">{t("mk_video")}</h2>
      <div className="videobox">
        <video ref={video} muted playsInline preload="auto" width="1048" height="1570"
          poster="/help/body-marks.jpg" src="/help/body-marks.mp4"
          onPlay={() => { setPaused(false); setEnded(false); }} onPause={() => setPaused(true)}
          onEnded={() => setEnded(true)} onError={() => setFailed(true)} />
        {paused && !ended && <button type="button" className="videoplay" aria-label={t("mk_videoPlay")} onClick={play}>▶</button>}
      </div>
      {failed && <p className="hint" role="status">{t("mk_videoFailed")}</p>}
      <div className="videobtns">
        {ended && <button type="button" className="ghost" onClick={play}>↻ {t("mk_videoAgain")}</button>}
        <button type="button" className="primary" disabled={!canClose} onClick={() => dialog.current.close()}>
          {!canClose ? t("mk_videoLeft", { n: left }) : t(ended || failed ? "mk_videoDone" : "mk_videoSkip")}
        </button>
      </div>
    </dialog>
  );
}
