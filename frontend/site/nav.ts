// Shared by the server-rendered sections and the client header, so it must not be a client module.

export const SECTIONS = [
  { href: "#problem", text: "Problem" },
  { href: "#approach", text: "Approach" },
  { href: "#process", text: "Process" },
  { href: "#example", text: "Example" },
  { href: "#capabilities", text: "Capabilities" },
  { href: "#trust", text: "Trust" },
];

export const WIDTH = "mx-auto w-full max-w-[76rem] px-5 sm:px-8";

export const darkButton =
  "group inline-flex h-11 items-center justify-center gap-2 rounded-full bg-ink px-6 text-sm font-medium text-white " +
  "transition-[background-color,transform] duration-300 hover:bg-[#2a2d33] active:translate-y-px";

/** The animation delay of an element with the class "rise" or "fade-up". */
export const delay = (ms: number) => ({ "--d": `${ms}ms` }) as React.CSSProperties;
