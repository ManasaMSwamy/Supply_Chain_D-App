import { ChangeEvent, useEffect, useMemo, useState } from "react";

type Profile = Record<string, string | null | undefined> & { id: string; email: string; is_active: boolean; role: string; username: string; created_at: string; updated_at?: string | null; profile_photo?: string | null };
type Props = { token: string; onSaved?: (profile: Profile) => void };
type Field = { key: string; label: string; multiline?: boolean };

const api = "/api/users/me/profile";
const MAX_PHOTO_BYTES = 2 * 1024 * 1024;
const IMAGE_TYPES = new Set(["image/jpeg", "image/png", "image/webp"]);

function fieldsForRole(role: string): Field[] {
  const common: Field[] = [
    { key: "contact_person", label: role === "Admin" ? "Full name" : "Responsible person / contact" },
    { key: "organization_name", label: role === "Hospital" ? "Hospital name" : role === "Pharmacy" ? "Pharmacy name" : "Organization / company" },
    { key: "phone", label: "Phone" }, { key: "email", label: "Email" },
    { key: "address", label: "Address", multiline: true }, { key: "city", label: "City" },
    { key: "state", label: "State" }, { key: "country", label: "Country" }, { key: "postal_code", label: "Postal code" },
    { key: "profile_description", label: "About", multiline: true },
  ];
  if (role === "Admin") return [{ key: "designation", label: "Designation" }, ...common];
  if (role === "Manufacturer") return [{ key: "license_number", label: "Manufacturing / license number" }, { key: "regulatory_number", label: "Regulatory information" }, ...common];
  if (role === "Distributor") return [{ key: "license_number", label: "Distributor / license number" }, { key: "operating_region", label: "Operating region" }, ...common];
  if (role === "Pharmacy") return [{ key: "license_number", label: "Pharmacy license / registration" }, ...common];
  if (role === "Hospital") return [{ key: "license_number", label: "Hospital registration / license" }, { key: "department", label: "Department / contact information" }, ...common];
  return common;
}

function defaultAvatar(name: string) {
  return `https://ui-avatars.com/api/?name=${encodeURIComponent(name)}&background=0f766e&color=fff&bold=true`;
}

function profilePhotoUrl(reference?: string | null) {
  const value = reference?.trim();
  if (!value) return null;
  if (/^https?:\/\//i.test(value)) return value;

  const cid = value
    .replace(/^ipfs:\/\//i, "")
    .replace(/^\/?ipfs\//i, "")
    .replace(/^\/+/, "");
  return cid ? `/api/users/profile-photo/${encodeURIComponent(cid)}` : null;
}

export default function ProfilePanel({ token, onSaved }: Props) {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [form, setForm] = useState<Record<string, string | null | undefined>>({});
  const [editing, setEditing] = useState(false);
  const [selectedPhoto, setSelectedPhoto] = useState<File | null>(null);
  const [photoPreview, setPhotoPreview] = useState<string | null>(null);
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(true);
  const fields = useMemo(() => fieldsForRole(profile?.role || ""), [profile?.role]);

  useEffect(() => {
    if (!selectedPhoto) {
      setPhotoPreview(null);
      return;
    }
    const preview = URL.createObjectURL(selectedPhoto);
    setPhotoPreview(preview);
    return () => URL.revokeObjectURL(preview);
  }, [selectedPhoto]);

  const load = async () => {
    setLoading(true);
    try {
      const response = await fetch(api, { headers: { Authorization: `Bearer ${token}` } });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Unable to load profile.");
      setProfile(data); setForm(data); setMessage("");
    } catch (error) { setMessage(error instanceof Error ? error.message : "Unable to load profile."); }
    finally { setLoading(false); }
  };

  useEffect(() => { void load(); }, [token]);

  const save = async () => {
    const response = await fetch(api, { method: "PUT", headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" }, body: JSON.stringify(form) });
    let data = await response.json();
    if (!response.ok) return setMessage(data.detail || "Profile update failed.");

    if (selectedPhoto) {
      const body = new FormData();
      body.append("photo", selectedPhoto);
      const photoResponse = await fetch("/api/users/me/profile-photo", { method: "POST", headers: { Authorization: `Bearer ${token}` }, body });
      const photoData = await photoResponse.json();
      if (!photoResponse.ok) {
        setProfile(data); setForm(data);
        return setMessage(photoData.detail || "Profile details were saved, but photo upload failed.");
      }
      data = photoData;
    }

    setProfile(data); setForm(data); setSelectedPhoto(null); setEditing(false); setMessage("Profile saved."); onSaved?.(data);
  };

  const selectPhoto = (event: ChangeEvent<HTMLInputElement>) => {
    if (!editing) return;
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    if (!IMAGE_TYPES.has(file.type) || file.size === 0 || file.size > MAX_PHOTO_BYTES) {
      setMessage("Use a JPEG, PNG, or WebP image no larger than 2 MB."); return;
    }
    setSelectedPhoto(file); setMessage("Photo selected. Save profile to upload it.");
  };

  if (loading) return <div className="p-6 text-slate-400">Loading profile…</div>;
  if (!profile) return <div className="p-6 text-rose-300">{message || "Unable to load profile."}</div>;
  const avatar = photoPreview || profilePhotoUrl(profile.profile_photo) || defaultAvatar(profile.contact_person || profile.username);

  return <section className="max-w-4xl mx-auto p-6 rounded-2xl border border-emerald-900/50 bg-slate-950/50">
    <div className="flex flex-wrap gap-5 items-center mb-6 border-b border-slate-800 pb-5">
      <img src={avatar} onError={(event) => { event.currentTarget.onerror = null; event.currentTarget.src = defaultAvatar(profile.contact_person || profile.username); }} className="w-20 h-20 rounded-full object-cover border border-emerald-500/40" alt="Profile" />
      <div className="flex-1"><h2 className="text-xl font-bold">My Profile</h2><p className="text-emerald-400 text-sm">{profile.role}</p><p className="text-xs text-slate-500 mt-1">{profile.organization_name || "Organization not set"}</p></div>
      {editing && <label className="text-xs text-emerald-300 cursor-pointer border border-emerald-500/30 rounded-lg px-3 py-2 hover:bg-emerald-950/30">Upload photo<input className="hidden" type="file" accept="image/jpeg,image/png,image/webp" onChange={selectPhoto} /></label>}
    </div>
    <div className="grid md:grid-cols-2 gap-4">{fields.map(({ key, label, multiline }) => <label key={key} className={`text-xs text-slate-400 ${multiline ? "md:col-span-2" : ""}`}>{label}{multiline ? <textarea disabled={!editing} value={form[key] || ""} onChange={(event) => setForm({ ...form, [key]: event.target.value })} className="mt-1 min-h-20 w-full p-2 rounded bg-slate-900 text-slate-100 disabled:opacity-70" /> : <input disabled={!editing} value={form[key] || ""} onChange={(event) => setForm({ ...form, [key]: event.target.value })} className="mt-1 w-full p-2 rounded bg-slate-900 text-slate-100 disabled:opacity-70" />}</label>)}</div>
    <p className="text-xs text-slate-500 mt-4">Created: {profile.created_at} · Last updated: {profile.updated_at || "—"}</p>
    {message && <p className="text-sm text-emerald-400 mt-2">{message}</p>}
    <div className="mt-5 flex gap-3">{editing ? <><button onClick={() => void save()} className="px-4 py-2 rounded bg-emerald-700">Save</button><button onClick={() => { setForm(profile); setSelectedPhoto(null); setEditing(false); setMessage(""); }} className="px-4 py-2 rounded bg-slate-700">Cancel</button></> : <button onClick={() => { setForm(profile); setSelectedPhoto(null); setEditing(true); setMessage(""); }} className="px-4 py-2 rounded bg-emerald-700">Edit Profile</button>}</div>
  </section>;
}
