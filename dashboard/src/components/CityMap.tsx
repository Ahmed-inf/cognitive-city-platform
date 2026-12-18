import maplibregl from "maplibre-gl";
import { useEffect, useRef } from "react";
import { SEV_COLOR, label, type City, type IncidentRow, type Mission } from "../api";

// Carto's free dark basemap (OpenStreetMap data). An offline site would serve its own tiles.
const STYLE = "https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json";
const OPEN = new Set(["new", "analysing", "awaiting_approval", "resuming", "active"]);

function dot(color: string, size: number, shape: "circle" | "square" = "circle") {
  const el = document.createElement("div");
  el.style.cssText = `width:${size}px;height:${size}px;background:${color};border:1.5px solid #0b0f14;border-radius:${
    shape === "circle" ? "50%" : "2px"
  };cursor:pointer`;
  return el;
}

export function CityMap({
  city,
  incidents,
  selected,
  onSelect,
  mission,
}: {
  city: City | null;
  incidents: IncidentRow[];
  selected: string | null;
  onSelect: (id: string) => void;
  mission: Mission | null;
}) {
  const box = useRef<HTMLDivElement>(null);
  const map = useRef<maplibregl.Map | null>(null);
  const incMarkers = useRef<Map<string, maplibregl.Marker>>(new Map());
  const droneMarker = useRef<maplibregl.Marker | null>(null);
  const coords = useRef<Map<string, [number, number]>>(new Map());

  // base map + static layers (cameras, sensors, facilities)
  useEffect(() => {
    if (!box.current || !city || map.current) return;
    const m = new maplibregl.Map({
      container: box.current,
      style: STYLE,
      center: [city.center.lon, city.center.lat],
      zoom: 11.3,
      attributionControl: { compact: true },
    });
    map.current = m;
    // the grid sizes this box after the first paint; follow every change, not only window resizes
    const ro = new ResizeObserver(() => m.resize());
    ro.observe(box.current);
    m.addControl(new maplibregl.NavigationControl({ showCompass: false }), "bottom-right");
    for (const c of city.cameras) {
      const loc = city.locations[c.location];
      if (!loc) continue;
      new maplibregl.Marker({ element: dot("#38bdf8", 9, "square") })
        .setLngLat([loc.lon + 0.0012, loc.lat + 0.0008])
        .setPopup(new maplibregl.Popup({ offset: 8 }).setHTML(`<b>${c.id}</b><br/>${c.name}`))
        .addTo(m);
    }
    for (const s of city.sensors) {
      const loc = city.locations[s.location];
      if (!loc) continue;
      new maplibregl.Marker({ element: dot("#a3e635", 8) })
        .setLngLat([loc.lon - 0.0012, loc.lat + 0.0008])
        .setPopup(new maplibregl.Popup({ offset: 8 }).setHTML(`<b>${s.id}</b><br/>${s.metrics.join(", ")}`))
        .addTo(m);
    }
    const icon: Record<string, string> = { hospital: "H", civil_defense: "F", police: "P", red_crescent: "RC" };
    for (const f of city.facilities) {
      const el = document.createElement("div");
      el.textContent = icon[f.type] ?? f.type[0].toUpperCase();
      el.style.cssText =
        "font:600 9px Inter,sans-serif;color:#a7b2be;background:#1a232d;border:1px solid #3a4757;border-radius:3px;padding:1px 3px;cursor:pointer";
      new maplibregl.Marker({ element: el })
        .setLngLat([f.lon, f.lat])
        .setPopup(new maplibregl.Popup({ offset: 8 }).setHTML(`<b>${f.name}</b><br/>${label(f.type)}`))
        .addTo(m);
    }
    for (const [id, loc] of Object.entries(city.locations)) {
      const el = document.createElement("div");
      el.textContent = id;
      el.style.cssText = "font:600 9px Inter,sans-serif;color:#7d8a99;pointer-events:none;transform:translateY(14px)";
      new maplibregl.Marker({ element: el }).setLngLat([loc.lon, loc.lat]).addTo(m);
    }
    return () => {
      ro.disconnect();
      m.remove();
      map.current = null;
    };
  }, [city]);

  // incidents
  useEffect(() => {
    const m = map.current;
    if (!m || !city) return;
    const seen = new Set<string>();
    for (const inc of incidents) {
      if (!OPEN.has(inc.status) && inc.incident_id !== selected) continue;
      const loc = inc.lat != null ? { lat: inc.lat, lon: inc.lon } : inc.location_id ? city.locations[inc.location_id] : null;
      if (!loc) continue;
      seen.add(inc.incident_id);
      const color = SEV_COLOR[inc.severity ?? ""] ?? "#7d8a99";
      let mk = incMarkers.current.get(inc.incident_id);
      if (!mk) {
        const el = document.createElement("div");
        el.addEventListener("click", () => onSelect(inc.incident_id));
        mk = new maplibregl.Marker({ element: el }).setLngLat([loc.lon, loc.lat]).addTo(m);
        incMarkers.current.set(inc.incident_id, mk);
      }
      mk.setLngLat([loc.lon, loc.lat]);
      coords.current.set(inc.incident_id, [loc.lon, loc.lat]);
      const el = mk.getElement();
      el.className = `incident-marker ${OPEN.has(inc.status) ? "live" : ""} ${inc.incident_id === selected ? "selected" : ""}`;
      el.style.background = color;
      el.style.color = color;
      el.title = `${inc.incident_id} ${label(inc.incident_type)} ${inc.severity ?? ""}`;
    }
    for (const [id, mk] of incMarkers.current) {
      if (!seen.has(id)) {
        mk.remove();
        incMarkers.current.delete(id);
      }
    }
  }, [incidents, selected, city, onSelect]);

  // fly to the selected incident
  useEffect(() => {
    const c = selected ? coords.current.get(selected) : null;
    if (c && map.current) map.current.flyTo({ center: c, zoom: Math.max(map.current.getZoom(), 13), speed: 1.4 });
  }, [selected]);

  // the drone, at the incident it was sent to (it reports from there)
  useEffect(() => {
    const m = map.current;
    if (!m) return;
    const flying = mission && !["landed", "aborted", "failed"].includes(mission.state);
    if (!flying) {
      droneMarker.current?.remove();
      droneMarker.current = null;
      return;
    }
    if (!droneMarker.current) {
      const el = document.createElement("div");
      el.innerHTML =
        '<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="#a78bfa" stroke-width="1.8"><circle cx="5" cy="5" r="3"/><circle cx="19" cy="5" r="3"/><circle cx="5" cy="19" r="3"/><circle cx="19" cy="19" r="3"/><path d="M7 7l3 3M17 7l-3 3M7 17l3-3M17 17l-3-3"/><rect x="9.5" y="9.5" width="5" height="5" rx="1" fill="#a78bfa"/></svg>';
      el.style.cssText = "filter:drop-shadow(0 0 6px #a78bfa)";
      droneMarker.current = new maplibregl.Marker({ element: el }).setLngLat([mission!.lon + 0.0015, mission!.lat - 0.001]).addTo(m);
    }
    droneMarker.current.getElement().title = `${mission!.drone_id}: ${label(mission!.state)}`;
  }, [mission]);

  // inline style: maplibre-gl.css sets .maplibregl-map { position: relative }, which would beat a class
  return <div ref={box} style={{ position: "absolute", inset: 0 }} />;
}
