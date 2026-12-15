import { Link } from "react-router-dom";

export default function WhyDonate() {
  return (
    <article className="card prose">
      <h1>Why donate blood?</h1>
      <p>
        Donating blood is one of the simplest ways to help a stranger. Philosophers have long stressed the value of
        selfless acts: Aristotle's virtue ethics, for example, puts kindness and generosity at the heart of a good life.
        Giving blood means giving a little of your time so that someone else can recover.
      </p>
      <p>
        The need is constant. Hospitals rely on donated blood for surgery, accident and emergency care, childbirth
        complications, and treatments such as chemotherapy. A single donation can be separated into components that
        help more than one patient.
      </p>
      <p>
        Every donation is screened before use, and donors get a short health check (pulse, blood pressure and
        haemoglobin) before giving blood.
      </p>
      <h2>Who can donate?</h2>
      <p>
        In this app, donors need to be between 18 and 65 years old. Final eligibility (weight, recent illness,
        medication, travel and time since your last donation) is always confirmed by blood bank staff on the day.
      </p>
      <Link to="/donate" className="btn btn-primary">Register as a donor</Link>
    </article>
  );
}
