import {
  ArrowRight,
  Bot,
  ClipboardCheck,
  Languages,
  MapPin,
  Megaphone,
  Sprout,
  UserRoundPlus,
} from "lucide-react";
import { Link } from "react-router-dom";

const services = [
  {
    icon: UserRoundPlus,
    title: "Farmer registration",
    text: "Create an agricultural profile and receive a unique Farmer Identification Number.",
  },
  {
    icon: Bot,
    title: "AI agricultural assistant",
    text: "Ask crop, soil, irrigation, pest, livestock, and best-practice questions in English or Hausa.",
  },
  {
    icon: ClipboardCheck,
    title: "Complaint reporting",
    text: "Submit and track agricultural complaints with a unique tracking number.",
  },
  {
    icon: Megaphone,
    title: "Official programmes",
    text: "View authorized agricultural programmes and announcements from relevant government departments.",
  },
];

export default function LandingPage() {
  return (
    <>
      <section className="hero">
        <div className="hero-inner">
          <div className="hero-copy">
            <p className="eyebrow">Agricultural digital services</p>
            <h1>Empowering farmers through AI and digital agricultural services.</h1>
            <p className="hero-text">
              Connecting farmers across Jigawa State with verified information,
              government services, and faster complaint resolution.
            </p>
            <div className="hero-actions">
              <Link className="button button-primary" to="/farmer/register">
                Register as a farmer <ArrowRight size={18} />
              </Link>
              <Link className="button button-secondary" to="/complaints/new">
                Report a complaint
              </Link>
            </div>
          </div>
          <div className="hero-visual" aria-label="J-AGRIC AI service overview">
            <div className="visual-orbit orbit-one" />
            <div className="visual-orbit orbit-two" />
            <div className="visual-card visual-card-main">
              <span className="visual-icon"><Sprout size={34} /></span>
              <strong>Farm support</strong>
              <small>Information • Complaints • Updates</small>
            </div>
            <div className="visual-card visual-card-location">
              <MapPin size={18} />
              <span>Jigawa State</span>
            </div>
            <div className="visual-card visual-card-language">
              <Languages size={18} />
              <span>English / Hausa</span>
            </div>
          </div>
        </div>
      </section>

      <section className="section" id="how-it-works">
        <div className="section-heading">
          <p className="eyebrow">How it works</p>
          <h2>Simple access to agricultural support</h2>
        </div>
        <div className="steps">
          <article><span>1</span><h3>Create a profile</h3><p>Register basic farmer and farm information.</p></article>
          <article><span>2</span><h3>Choose a service</h3><p>Ask a question, report a problem, or view programmes.</p></article>
          <article><span>3</span><h3>Track progress</h3><p>Receive updates and follow official action from submission to resolution.</p></article>
        </div>
      </section>

      <section className="section section-tinted" id="services">
        <div className="section-heading">
          <p className="eyebrow">Citizen services</p>
          <h2>Support designed for farmers</h2>
        </div>
        <div className="service-grid">
          {services.map(({ icon: Icon, title, text }) => (
            <article className="service-card" key={title}>
              <span className="service-icon"><Icon size={24} /></span>
              <h3>{title}</h3>
              <p>{text}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="section" id="programmes">
        <div className="programme-banner">
          <div>
            <p className="eyebrow">Government programmes</p>
            <h2>Clear information from authorized departments</h2>
            <p>
              Programme publication is controlled through role-based access.
              Information should be identified as official only after authorization.
            </p>
          </div>
          <Link className="button button-primary" to="/programmes">
            View programmes <ArrowRight size={18} />
          </Link>
        </div>
      </section>
    </>
  );
}
