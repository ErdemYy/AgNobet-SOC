import type { IconName } from "@/lib/navigation";

/**
 * AğNöbet 2.0 line icon set: 24px grid, 1.6px stroke, round caps. Drawn for this product (no icon package): it keeps
 * the bundle free of a dependency and lets every icon share one visual weight.
 */
type Extra = "expand" | "shrink" | "menu" | "close" | "bell" | "chevron" | "collapse" | "refresh" | "clock" | "external" | "lock" | "traffic" | "user" | "logout" | "info" | "play" | "down" | "node" | "pause" | "power" | "loop" | "unknown" | "link" | "motion" | "still" | "phone" | "tv" | "printer" | "laptop" | "question" | "plug" | "box" | "plus" | "minus" | "centre";
const PATHS: Record<IconName | Extra, string> = {
  grid: "M4 4h6v7H4zM14 4h6v4h-6zM14 12h6v8h-6zM4 15h6v5H4z",
  topology: "M12 3a2 2 0 1 0 0 4 2 2 0 0 0 0-4ZM5 16a2 2 0 1 0 0 4 2 2 0 0 0 0-4ZM19 16a2 2 0 1 0 0 4 2 2 0 0 0 0-4ZM12 7v5M12 12l-5.6 4.4M12 12l5.6 4.4",
  pulse: "M3 12h4l2.5-6 4 12 2.5-6H21",
  list: "M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01",
  shield: "M12 3 4.5 6v5.5c0 4.6 3.2 8 7.5 9.5 4.3-1.5 7.5-4.9 7.5-9.5V6zM12 8v4M12 15.5h.01",
  case: "M4 7h16v12H4zM9 7V5h6v2M4 12h16",
  orbit: "M12 9.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5ZM3.5 12c0-2.5 3.8-4.5 8.5-4.5s8.5 2 8.5 4.5-3.8 4.5-8.5 4.5S3.5 14.5 3.5 12Z",
  spark: "M12 3v4M12 17v4M3 12h4M17 12h4M6.3 6.3l2.4 2.4M15.3 15.3l2.4 2.4M6.3 17.7l2.4-2.4M15.3 8.7l2.4-2.4",
  search: "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14ZM20 20l-4-4",
  globe: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM3 12h18M12 3c2.5 2.6 3.7 5.6 3.7 9s-1.2 6.4-3.7 9c-2.5-2.6-3.7-5.6-3.7-9S9.5 5.6 12 3Z",
  cpu: "M7 7h10v10H7zM10 10h4v4h-4zM9 3v4M15 3v4M9 17v4M15 17v4M3 9h4M3 15h4M17 9h4M17 15h4",
  flask: "M9 3h6M10 3v6l-5 9a2 2 0 0 0 1.8 3h10.4a2 2 0 0 0 1.8-3l-5-9V3M7.5 15h9",
  flow: "M5 4h5v5H5zM14 15h5v5h-5zM7.5 9v3a3 3 0 0 0 3 3h3.5",
  bolt: "M13 3 5 13.5h6L10 21l8-10.5h-6z",
  history: "M4 12a8 8 0 1 0 2.4-5.7M4 4v4h4M12 8v4l3 2",
  lab: "M9 3h6M10 3v5.5L5.5 17a2.5 2.5 0 0 0 2.2 3.7h8.6a2.5 2.5 0 0 0 2.2-3.7L14 8.5V3",
  chart: "M4 20V4M4 20h16M8 16v-5M12 16V8M16 16v-3",
  doc: "M7 3h7l4 4v14H7zM14 3v4h4M10 12h5M10 16h5",
  sensor: "M12 12h.01M8.5 15.5a5 5 0 0 1 0-7M15.5 8.5a5 5 0 0 1 0 7M5.6 18.4a9 9 0 0 1 0-12.8M18.4 5.6a9 9 0 0 1 0 12.8",
  heart: "M3 12h4l2-4 3 8 2-4h7",
  users: "M16 20v-1.5a3.5 3.5 0 0 0-3.5-3.5h-5A3.5 3.5 0 0 0 4 18.5V20M10 4a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7ZM20 20v-1.5a3.5 3.5 0 0 0-2.5-3.4M15.5 4.2a3.5 3.5 0 0 1 0 6.6",
  audit: "M7 3h10v18H7zM10 7h4M10 11h4M10 15h2",
  tablet: "M6 3h12v18H6zM11 18h2",
  phone: "M7.5 3h9v18h-9zM11 18h2",
  tv: "M3 6h18v11H3zM8 20.5h8",
  printer: "M7 8.5V3.5h10v5M7 17H4V8.5h16V17h-3M7 13.5h10v7H7z",
  laptop: "M5.5 5h13v10h-13zM3 19h18",
  plug: "M9 3v5M15 3v5M6 8h12v3.5a6 6 0 0 1-12 0zM12 17.5V21",
  box: "M4 8l8-4.5L20 8v8l-8 4.5L4 16zM4 8l8 4.5L20 8M12 12.5v8",
  question: "M9 9.3a3 3 0 1 1 4.4 2.6c-1 .5-1.4 1.2-1.4 2.3M12 17.6h.01",
  plus: "M12 5v14M5 12h14",
  minus: "M5 12h14",
  expand: "M9 4H4v5M15 4h5v5M15 20h5v-5M9 20H4v-5M4 4l6 6M20 4l-6 6M20 20l-6-6M4 20l6-6",
  shrink: "M4 10h6V4M20 10h-6V4M20 14h-6v6M4 14h6v6M10 10 4 4M14 10l6-6M14 14l6 6M10 14l-6 6",
  centre: "M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5M12 11.2a.8.8 0 1 0 0 1.6.8.8 0 0 0 0-1.6Z",
  gear: "M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6ZM12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1M16.6 16.6l2.1 2.1M5.3 18.7l2.1-2.1M16.6 7.4l2.1-2.1",
  alert: "M12 4 2.8 19.5h18.4zM12 10v4.5M12 17.2h.01",
  clipboard: "M8 4.5H6v16h12v-16h-2M9 3h6v3H9zM9 11h6M9 15h4",
  monitor: "M3.5 5h17v11h-17zM9 20h6M12 16v4",
  cloud: "M7 18.5h10.5a4 4 0 0 0 .6-8 6 6 0 0 0-11.5 1.6A3.3 3.3 0 0 0 7 18.5Z",
  router: "M4 14h16v5H4zM7.5 16.5h.01M11 16.5h.01M8.5 10.5a5 5 0 0 1 7 0M6 8a8.5 8.5 0 0 1 12 0M12 13v-1",
  server: "M4 4.5h16v6H4zM4 13.5h16v6H4zM7.5 7.5h.01M7.5 16.5h.01M11 7.5h6M11 16.5h6",
  broadcast: "M12 11a1.5 1.5 0 1 0 0 3 1.5 1.5 0 0 0 0-3ZM8 16.5a5.5 5.5 0 0 1 0-7.5M16 9a5.5 5.5 0 0 1 0 7.5M5.2 19.3a9.5 9.5 0 0 1 0-13.6M18.8 5.7a9.5 9.5 0 0 1 0 13.6",
  traffic: "M7 20V5M3.5 8.5 7 5l3.5 3.5M17 4v15M13.5 15.5 17 19l3.5-3.5",
  user: "M12 4a4 4 0 1 0 0 8 4 4 0 0 0 0-8ZM4.5 20.5a7.5 7.5 0 0 1 15 0",
  logout: "M14 4h5v16h-5M10 8l-4 4 4 4M6 12h10",
  info: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM12 11v5M12 7.8h.01",
  play: "M8 5.5v13l11-6.5z",
  pause: "M9 5.5v13M15 5.5v13",
  motion: "M3 9c3-4 6 4 9 0s6-4 9 0M3 15c3-4 6 4 9 0s6-4 9 0",
  still: "M3 9h18M3 15h18",
  power: "M12 3.5v8M7.2 6.6a7.5 7.5 0 1 0 9.6 0",
  down: "M6 9l6 6 6-6",
  node: "M12 7.5a4.5 4.5 0 1 0 0 9 4.5 4.5 0 0 0 0-9ZM12 3v4.5M12 16.5V21M3 12h4.5M16.5 12H21",
  loop: "M7 7h9a4 4 0 0 1 0 10H6M9.5 13.5 6 17l3.5 3.5",
  link: "M10 14a4 4 0 0 1 0-5.6l3-3a4 4 0 0 1 5.6 5.6l-1.5 1.5M14 10a4 4 0 0 1 0 5.6l-3 3A4 4 0 0 1 5.4 13l1.5-1.5",
  unknown: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM9.6 9.4a2.5 2.5 0 1 1 3.6 2.2c-.8.4-1.2.9-1.2 1.8M12 16.5h.01",
  menu: "M4 7h16M4 12h16M4 17h16",
  close: "M6 6l12 12M18 6 6 18",
  bell: "M6 16V11a6 6 0 1 1 12 0v5l1.5 2h-15zM10 20.5h4",
  chevron: "M9 6l6 6-6 6",
  collapse: "M15 6l-6 6 6 6M5 4v16",
  refresh: "M20 12a8 8 0 1 1-2.3-5.7M20 4v5h-5",
  clock: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM12 7v5l3 2",
  external: "M14 4h6v6M20 4l-9 9M18 14v6H4V6h6",
  lock: "M6 11h12v10H6zM8.5 11V8a3.5 3.5 0 0 1 7 0v3",
};

export type AnyIcon = keyof typeof PATHS;

export function Icon({ name, size = 18, className }: { name: AnyIcon; size?: number; className?: string | undefined }) {
  return <svg viewBox="0 0 24 24" width={size} height={size} fill="none" stroke="currentColor" strokeWidth="1.6"
    strokeLinecap="round" strokeLinejoin="round" aria-hidden focusable="false" className={className}><path d={PATHS[name]} /></svg>;
}
