"use client";

import { useMemo, useState } from "react";
import { Select } from "@/components/ui/base";
import type { AssetNode } from "@/types";

interface EquipmentCascadeSelectProps {
  assets: AssetNode[];
  onChange: (assetNodeId: string) => void;
  disabled?: boolean;
}

/**
 * Pemilihan equipment berjenjang: System -> Sub System -> Equipment -> Sub Equipment.
 * Nilai akhir yang dikirim lewat onChange adalah node TERDALAM yang sudah dipilih --
 * kalau suatu Equipment tidak punya anak Sub Equipment, memilih Equipment saja sudah
 * final; kalau punya anak, wajib lanjut pilih Sub Equipment (jadwal inspeksi PRD §4.4
 * biasanya menyasar level equipment/sub_equipment, bukan spare part individual).
 */
export function EquipmentCascadeSelect({ assets, onChange, disabled }: EquipmentCascadeSelectProps) {
  const [systemId, setSystemId] = useState("");
  const [subSystemId, setSubSystemId] = useState("");
  const [equipmentId, setEquipmentId] = useState("");
  const [subEquipmentId, setSubEquipmentId] = useState("");

  const systems = useMemo(() => assets.filter((a) => a.level === "system"), [assets]);
  const subSystems = useMemo(
    () => (systemId ? assets.filter((a) => a.level === "sub_system" && a.parent_id === systemId) : []),
    [assets, systemId]
  );
  const equipments = useMemo(
    () => (subSystemId ? assets.filter((a) => a.level === "equipment" && a.parent_id === subSystemId) : []),
    [assets, subSystemId]
  );
  const subEquipments = useMemo(
    () => (equipmentId ? assets.filter((a) => a.level === "sub_equipment" && a.parent_id === equipmentId) : []),
    [assets, equipmentId]
  );

  function emit(next: { system?: string; subSystem?: string; equipment?: string; subEquipment?: string }) {
    const finalId = next.subEquipment || next.equipment || next.subSystem || next.system || "";
    onChange(finalId);
  }

  return (
    <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
      <div>
        <label className="mb-1 block text-xs text-gray-500">System</label>
        <Select
          disabled={disabled}
          value={systemId}
          onChange={(e) => {
            const v = e.target.value;
            setSystemId(v);
            setSubSystemId("");
            setEquipmentId("");
            setSubEquipmentId("");
            emit({ system: v });
          }}
        >
          <option value="">Pilih System…</option>
          {systems.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name}
            </option>
          ))}
        </Select>
      </div>

      <div>
        <label className="mb-1 block text-xs text-gray-500">Sub System</label>
        <Select
          disabled={disabled || !systemId}
          value={subSystemId}
          onChange={(e) => {
            const v = e.target.value;
            setSubSystemId(v);
            setEquipmentId("");
            setSubEquipmentId("");
            emit({ system: systemId, subSystem: v });
          }}
        >
          <option value="">{systemId ? "Pilih Sub System…" : "-"}</option>
          {subSystems.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name}
            </option>
          ))}
        </Select>
      </div>

      <div>
        <label className="mb-1 block text-xs text-gray-500">Equipment</label>
        <Select
          disabled={disabled || !subSystemId}
          value={equipmentId}
          onChange={(e) => {
            const v = e.target.value;
            setEquipmentId(v);
            setSubEquipmentId("");
            emit({ system: systemId, subSystem: subSystemId, equipment: v });
          }}
        >
          <option value="">{subSystemId ? "Pilih Equipment…" : "-"}</option>
          {equipments.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name}
            </option>
          ))}
        </Select>
      </div>

      <div>
        <label className="mb-1 block text-xs text-gray-500">
          Sub Equipment {subEquipments.length === 0 && equipmentId && <span className="text-gray-400">(tidak ada)</span>}
        </label>
        <Select
          disabled={disabled || !equipmentId || subEquipments.length === 0}
          value={subEquipmentId}
          onChange={(e) => {
            const v = e.target.value;
            setSubEquipmentId(v);
            emit({ system: systemId, subSystem: subSystemId, equipment: equipmentId, subEquipment: v });
          }}
        >
          <option value="">{equipmentId ? (subEquipments.length ? "Pilih Sub Equipment…" : "-") : "-"}</option>
          {subEquipments.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name}
            </option>
          ))}
        </Select>
      </div>
    </div>
  );
}