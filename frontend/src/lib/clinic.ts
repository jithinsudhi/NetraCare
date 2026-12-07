// Fictional clinic details. All data in this project is synthetic.
export const clinic = {
  name: "NetraCare",
  tagline: "Eye care clinic",
  phone: "+91 90000 00000",
  email: "hello@netracare.example",
  address: ["12 Lakeview Road", "Indiranagar", "Bengaluru 560038"],
  hours: [
    { days: "Monday – Saturday", time: "9:00 AM – 1:00 PM, 2:00 PM – 6:00 PM" },
    { days: "Lunch break", time: "1:00 PM – 2:00 PM" },
    { days: "Sunday & public holidays", time: "Closed" },
  ],
};

export const services = [
  { name: "Cataract", text: "Assessment, surgical planning and post-operative follow-up for clouded lenses." },
  { name: "Glaucoma", text: "Pressure checks, field tests and long-term management to protect the optic nerve." },
  { name: "Retina", text: "Diagnosis and care for diabetic eye disease, macular conditions and retinal problems." },
  { name: "Cornea & Dry eye", text: "Treatment for corneal disease, infections and chronic dry, irritated eyes." },
  { name: "Refractive", text: "Vision correction consultations and spectacle and contact lens prescriptions." },
  { name: "Paediatric & Squint", text: "Gentle eye exams for children and treatment for squint and lazy eye." },
];
