"use client";
import { useEffect, useState } from "react";
import { api } from "./api";

export interface PatientProfile { id: string; patient_code: string; first_name: string; last_name: string; blood_group: string; [k: string]: any; }

export function usePatient() {
  const [patient, setPatient] = useState<PatientProfile | null>(null);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    api.myProfile().then(setPatient).catch(() => setPatient(null)).finally(() => setLoading(false));
  }, []);
  return { patient, loading };
}
