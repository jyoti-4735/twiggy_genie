// Browser speech APIs: speech input works in Chrome and Edge.
const Recognition = (window as any).SpeechRecognition ?? (window as any).webkitSpeechRecognition;

export const canListen = Boolean(Recognition);

export function listen(onText: (text: string) => void, onEnd: () => void) {
  const r = new Recognition();
  r.lang = "en-IN";
  r.onresult = (e: any) => onText(e.results[0][0].transcript);
  r.onend = onEnd;
  r.onerror = onEnd;
  r.start();
  return () => r.stop();
}

export function speak(text: string) {
  if (!("speechSynthesis" in window)) return;
  speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text.replace(/\*\*/g, "").replace(/₹/g, "rupees "));
  u.lang = "en-IN";
  speechSynthesis.speak(u);
}
