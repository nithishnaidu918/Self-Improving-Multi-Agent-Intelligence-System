import Script from "next/script";

export default function Studio() {
  return <><main id="studio" /><Script src="/studio/studio.js" strategy="afterInteractive" /></>;
}
