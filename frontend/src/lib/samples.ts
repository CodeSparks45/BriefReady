/**
 * Input-only sample prompt templates for quick manual testing.
 * These are plain prompt strings submitted to the real FastAPI backend —
 * never fake generated briefs or mock verification outputs.
 */

export const MAX_SOURCE_CHARS = 10000;

export const ROUND_1_BAKERY_SAMPLE =
  "Need a modern website for my bakery. Keep it simple. It should have a menu and an order page. Budget around 30k. Need it ASAP. I will send the logo later.";

export interface SamplePrompt {
  id: string;
  label: string;
  title: string;
  text: string;
}

export const SAMPLE_PROMPTS: SamplePrompt[] = [
  {
    id: "bakery-round-1",
    label: "Round 1 Bakery Request",
    title: "Bakery Website & Online Order Page",
    text: ROUND_1_BAKERY_SAMPLE,
  },
  {
    id: "clinic-booking",
    label: "Dental Clinic Booking",
    title: "Clinic Appointment Website",
    text: "Want a clean site for our dental clinic where patients can check services and book appointments online. Needs to load fast on phones and look trustworthy. Maybe WhatsApp reminders too. We can spend about 45k and want it live next month.",
  },
];
