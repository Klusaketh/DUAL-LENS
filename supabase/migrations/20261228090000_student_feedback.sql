-- This text is deliberately separate from the judge's internal justification.
ALTER TABLE manual_reviews ADD COLUMN student_feedback text;
GRANT UPDATE (student_feedback) ON manual_reviews TO dual_lens_app;
