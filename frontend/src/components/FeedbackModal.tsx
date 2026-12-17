import { useState } from "react";
import { GITHUB_URL } from "../data/showcaseContent";
import { formatUtmTag, type UtmParams } from "../utils/utm";

export function FeedbackModal({ utm }: { utm: UtmParams }) {
  const [open, setOpen] = useState(false);
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState("");
  const [envToken, setEnvToken] = useState("");
  const [showToken, setShowToken] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successUrl, setSuccessUrl] = useState<string | null>(null);
  const [confirmDiscard, setConfirmDiscard] = useState(false);

  const hasDraft = Boolean(email.trim() || message.trim() || envToken.trim());

  const handleRequestClose = () => {
    if (hasDraft && !successUrl) {
      setConfirmDiscard(true);
      return;
    }
    resetAndClose();
  };

  const resetAndClose = () => {
    setEmail("");
    setMessage("");
    setEnvToken("");
    setError(null);
    setSuccessUrl(null);
    setConfirmDiscard(false);
    setOpen(false);
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccessUrl(null);

    if (email.trim() && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setError("Enter a valid contact email or leave email blank.");
      return;
    }
    if (message.trim().length < 10) {
      setError("Describe your question or endpoint setup in at least 10 characters.");
      return;
    }

    const utmNote = formatUtmTag(utm);
    const bodyLines = [
      message.trim(),
      "",
      email.trim() ? `Contact: ${email.trim()}` : null,
      envToken.trim() ? `Target Token Env: ${envToken.trim()}` : null,
      utmNote ? `Source Attribution: ${utmNote}` : null,
    ]
      .filter((ln): ln is string => ln !== null)
      .join("\n");

    const issueHref = `${GITHUB_URL}/issues/new?title=${encodeURIComponent(
      "[ContextProof] User Feedback"
    )}&body=${encodeURIComponent(bodyLines)}`;
    setSuccessUrl(issueHref);
  };

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        aria-label="Open Contact and Feedback modal"
        className="no-print fixed bottom-5 right-5 z-40 inline-flex items-center gap-2 bg-white hover:bg-white/90 text-[#FF0000] font-semibold text-xs px-4 py-2.5 rounded-full shadow-lg ring-1 ring-black/15 transition-transform hover:-translate-y-0.5 cursor-pointer"
      >
        <span>Contact / Issue</span>
      </button>

      {open && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Contact & Issue Feedback"
          className="no-print fixed inset-0 z-[75] bg-black/75 backdrop-blur-sm flex items-center justify-center p-4"
          onClick={(e) => {
            if (e.target === e.currentTarget) handleRequestClose();
          }}
        >
          <div className="w-full max-w-lg bg-[#FF0000] text-white rounded-2xl ring-2 ring-white/40 p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="font-serif italic text-2xl text-white">Contact &amp; Feedback</h3>
              <button
                type="button"
                onClick={handleRequestClose}
                className="px-2.5 py-1 rounded bg-black/25 hover:bg-black/40 text-xs font-mono cursor-pointer"
              >
                Close
              </button>
            </div>

            {confirmDiscard ? (
              <div className="bg-black/30 rounded-xl p-4 ring-1 ring-white/25 space-y-3">
                <p className="text-sm text-white font-medium">
                  Discard unsaved feedback draft?
                </p>
                <div className="flex justify-end gap-2">
                  <button
                    type="button"
                    onClick={() => setConfirmDiscard(false)}
                    className="px-3 py-1.5 rounded-full bg-black/30 text-xs text-white cursor-pointer"
                  >
                    Keep Editing
                  </button>
                  <button
                    type="button"
                    onClick={resetAndClose}
                    className="px-3 py-1.5 rounded-full bg-white text-[#FF0000] text-xs font-semibold cursor-pointer"
                  >
                    Discard Draft
                  </button>
                </div>
              </div>
            ) : (
              <form onSubmit={handleSubmit} className="space-y-3" noValidate>
                {error && (
                  <div
                    role="alert"
                    className="bg-black/40 border border-white/50 text-white text-xs px-3.5 py-2.5 rounded-xl"
                  >
                    {error}
                  </div>
                )}

                {successUrl && (
                  <div
                    role="status"
                    className="bg-white text-[#FF0000] text-xs px-4 py-3 rounded-xl space-y-2"
                  >
                    <p className="font-semibold">Validated cleanly. Ready to submit on GitHub:</p>
                    <a
                      href={successUrl}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-block underline font-mono break-all"
                    >
                      Open Pre-filled GitHub Issue ↗
                    </a>
                  </div>
                )}

                <label className="block text-xs font-medium text-white/90">
                  Contact Email (optional)
                  <input
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="you@company.dev"
                    className="mt-1 w-full bg-black/25 border border-white/30 rounded-xl px-3 py-2 text-sm text-white placeholder:text-white/55 outline-none focus:border-white"
                  />
                </label>

                <label className="block text-xs font-medium text-white/90">
                  Reference Token / Header Label (never sent anywhere)
                  <div className="mt-1 flex items-center gap-2">
                    <input
                      type={showToken ? "text" : "password"}
                      value={envToken}
                      onChange={(e) => setEnvToken(e.target.value)}
                      placeholder="CONTEXTPROOF_API_KEY"
                      className="w-full bg-black/25 border border-white/30 rounded-xl px-3 py-2 text-sm font-mono text-white placeholder:text-white/55 outline-none focus:border-white"
                    />
                    <button
                      type="button"
                      onClick={() => setShowToken((v) => !v)}
                      aria-label={showToken ? "Hide reference value" : "Show reference value"}
                      className="px-3 py-2 rounded-xl bg-black/30 hover:bg-black/45 border border-white/25 text-xs font-mono shrink-0 cursor-pointer"
                    >
                      {showToken ? "Hide" : "Show"}
                    </button>
                  </div>
                </label>

                <label className="block text-xs font-medium text-white/90">
                  Message *
                  <textarea
                    rows={3}
                    value={message}
                    onChange={(e) => setMessage(e.target.value)}
                    placeholder="Share a regression report, endpoint config question, or feature request..."
                    className="mt-1 w-full bg-black/25 border border-white/30 rounded-xl px-3 py-2 text-sm text-white placeholder:text-white/55 outline-none focus:border-white"
                  />
                </label>

                <div className="flex items-center justify-end gap-2 pt-1">
                  <button
                    type="button"
                    onClick={handleRequestClose}
                    className="px-4 py-2 rounded-full bg-black/25 hover:bg-black/40 text-xs font-medium cursor-pointer"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    className="px-4 py-2 rounded-full bg-white hover:bg-white/90 text-[#FF0000] text-xs font-semibold cursor-pointer"
                  >
                    Validate &amp; Prepare Issue
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}
    </>
  );
}
export default FeedbackModal;
