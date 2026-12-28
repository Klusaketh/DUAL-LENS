/** Keep the original Academy artwork on a white background. */
export function PartnerLogo({ src = "/calibo-ai-academy.png" }: { src?: string }) {
  return (
    <span className="dl-academy">
      <img src={src} alt="Calibo AI Academy" width="196" height="61" />
    </span>
  );
}
