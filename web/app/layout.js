export const metadata = { title: "Evo · Workflow studio", description: "Inspect and improve agent workflows." };

export default function Layout({ children }) {
  return <html lang="en"><head><link rel="stylesheet" href="/studio/studio.css" /></head><body>{children}</body></html>;
}
