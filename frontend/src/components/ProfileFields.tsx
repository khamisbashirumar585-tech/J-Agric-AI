import { MapPin } from "lucide-react";
import { useLgas, useWards } from "../lib/hooks";

export type ProfileValues = {
  gender: string;
  lga_id: string;
  ward_id: string;
  community: string;
  farm_location: string;
  farming_type: string;
  farm_size: string;
  primary_crops: string;
};

export const EMPTY_PROFILE: ProfileValues = {
  gender: "",
  lga_id: "",
  ward_id: "",
  community: "",
  farm_location: "",
  farming_type: "",
  farm_size: "",
  primary_crops: "",
};

export function profilePayload(values: ProfileValues) {
  return {
    gender: values.gender || null,
    lga_id: values.lga_id,
    ward_id: values.ward_id,
    community: values.community.trim(),
    farm_location: values.farm_location.trim() || null,
    farming_type: values.farming_type.trim(),
    farm_size: values.farm_size.trim() || null,
    primary_crops: values.primary_crops.trim() || null,
  };
}

/** The farm and location questions, shared by registration and the profile editor. */
export default function ProfileFields({ values, onChange }: { values: ProfileValues; onChange: (next: ProfileValues) => void }) {
  const { lgas, error: lgaError } = useLgas();
  const { wards, error: wardError } = useWards(values.lga_id);
  const set = (field: keyof ProfileValues, value: string) => onChange({ ...values, [field]: value, ...(field === "lga_id" ? { ward_id: "" } : {}) });

  return (
    <fieldset>
      <legend>Farm and location</legend>
      <div className="form-grid">
        <label>
          Local Government Area
          <select value={values.lga_id} onChange={(event) => set("lga_id", event.target.value)} required>
            <option value="">Select LGA</option>
            {lgas.map((lga) => <option value={lga.id} key={lga.id}>{lga.name}</option>)}
          </select>
        </label>
        <label>
          Ward
          <select value={values.ward_id} onChange={(event) => set("ward_id", event.target.value)} required disabled={!wards.length}>
            <option value="">{wards.length ? "Select ward" : values.lga_id ? "No wards configured" : "Select LGA first"}</option>
            {wards.map((ward) => <option value={ward.id} key={ward.id}>{ward.name}</option>)}
          </select>
        </label>
        <label>
          Community or village
          <input value={values.community} onChange={(event) => set("community", event.target.value)} minLength={2} required />
        </label>
        <label>
          <span><MapPin size={15} /> Farm location <span className="optional">(optional)</span></span>
          <input value={values.farm_location} onChange={(event) => set("farm_location", event.target.value)} />
        </label>
        <label>
          Type of farming
          <input value={values.farming_type} onChange={(event) => set("farming_type", event.target.value)} placeholder="Crop, livestock, mixed..." minLength={2} required />
        </label>
        <label>
          Farm size <span className="optional">(optional)</span>
          <input value={values.farm_size} onChange={(event) => set("farm_size", event.target.value)} placeholder="For example, 2 hectares" />
        </label>
        <label className="full-width">
          Primary crops <span className="optional">(optional)</span>
          <input value={values.primary_crops} onChange={(event) => set("primary_crops", event.target.value)} placeholder="For example, millet, maize, rice" />
        </label>
        <label>
          Gender <span className="optional">(optional)</span>
          <select value={values.gender} onChange={(event) => set("gender", event.target.value)}>
            <option value="">Prefer not to say</option>
            <option value="female">Female</option>
            <option value="male">Male</option>
          </select>
        </label>
      </div>
      {(lgaError || wardError) && <p className="form-message form-error" role="alert">{lgaError || wardError}</p>}
    </fieldset>
  );
}
