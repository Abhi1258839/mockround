// Simple line icons (no emoji in the UI, per CLAUDE.md section 3).

const PATHS = {
  arrowRight: "M5 12h14M13 6l6 6-6 6",
  arrowLeft: "M19 12H5M11 6l-6 6 6 6",
  clock: "M12 7v5l3 2M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z",
  mic: "M12 15a3 3 0 0 0 3-3V6a3 3 0 0 0-6 0v6a3 3 0 0 0 3 3Zm6-3a6 6 0 0 1-12 0m6 6v3",
  micOff: "M9 9v3a3 3 0 0 0 5 2.2M15 11V6a3 3 0 0 0-5.7-1.3M6 12a6 6 0 0 0 9.5 4.9M12 18v3M4 4l16 16",
  sound: "M4 10v4h4l5 4V6l-5 4H4ZM16.5 9a4 4 0 0 1 0 6M19 6.5a8 8 0 0 1 0 11",
  soundOff: "M4 10v4h4l5 4V6l-5 4H4ZM17 10l4 4M21 10l-4 4",
  keyboard: "M3 7h18v10H3zM7 11h.01M11 11h.01M15 11h.01M8 14h8",
  bulb: "M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0 0 12 3Z",
  check: "M5 12l5 5L20 7",
  x: "M6 6l12 12M18 6L6 18",
  play: "M8 5v14l11-7z",
  share: "M4 12v7h16v-7M12 3v12M7 8l5-5 5 5",
  refresh: "M20 11a8 8 0 1 0-2.3 5.7M20 5v6h-6",
  plus: "M12 5v14M5 12h14",
  chevronDown: "M6 9l6 6 6-6",
  laptop: "M4 6h16v10H4zM2 19h20",
  upload: "M12 16V4M7 9l5-5 5 5M4 20h16",
  file: "M14 3H6v18h12V7l-4-4Zm0 0v4h4",
  send: "M4 12l16-8-6 16-2-7-8-1Z",
  skip: "M5 5l8 7-8 7zM16 5v14",
  flag: "M5 21V4h11l-2 4 2 4H5",
  logout: "M15 4h4v16h-4M10 8l-4 4 4 4M6 12h10",
} as const;

export type IconName = keyof typeof PATHS;

export function Icon({ name, size = 18, className = "" }: { name: IconName; size?: number; className?: string }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      <path d={PATHS[name]} />
    </svg>
  );
}
