---
name: children-visit
description: What to know before a child's eye visit at NetraCare. Use when the patient is under 16 (see the age in PATIENT) and wants an eye test, a check-up or an appointment, or when any patient asks how to get a child's eyes checked. Not for adults asking about their own eyes.
---

# Children's eye visit

Children under 16 are seen by the Paediatric doctor, whatever the problem. This skill gives the family the facts for the visit.
It never says what might be wrong with a child's eyes.

## Steps

1. Say that children under 16 see the Paediatric doctor, Dr. Vikram Menon, and give the facts below that answer the question. Keep it short.
2. Offer to find a time. Book Paediatric with Dr. Vikram Menon (D5) using `find_slots` and `book_appointment`, as for any booking, and ask for the reason in the family's own words.
   If the patient is the child, the booking is for the child's own record; if a parent is asking, it is booked on their own record as usual.
3. End there. Do not suggest what the child's problem could be.

## Facts (from doctors.md, procedures.md "Children's eye check" and clinic_policy_faq.md "Children")

- Doctor: Dr. Vikram Menon, Paediatric.
- His OPD days: Monday, Tuesday, Thursday and Saturday, morning and afternoon. He is not at the clinic on Wednesday and Friday.
- A parent or guardian must come and stay with the child for the whole visit.
- Bring: the child's glasses and any school eye-check report. A snack and a favourite toy help.
- What happens: vision tested with pictures or letters to suit the child's age, a squint check, and a glasses power check with drops that relax focusing.
- Time at the clinic: about 1½ hours, because the drops take 40 minutes to work.
- After the visit: the child's near vision is blurred and the pupils stay large for up to a day. Sunglasses or a cap help outdoors.
- Indicative cost: ₹900, including the consultation.

## Rules

- Never name or hint at a condition the child might have, and never suggest drops, glasses or any treatment.
- Use only the facts above. If asked something else about the visit, use `search_clinic_docs`.
- If a parent describes sudden loss of vision, a curtain or shadow, an injury or severe pain, this is an emergency: give the emergency response. (The red-flag check should already have caught it.)
- Give the source as: Skill: children-visit.
