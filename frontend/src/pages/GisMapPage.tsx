import React, { useEffect, useRef, useState } from "react";
import L from "leaflet";
import { api } from "../lib/api";
import type { GisPayload, GisStation } from "../types";
import { aqiColor, fmtNum, formatTimeIST, pm25Color } from "../lib/aqi";
import { Badge, Card, CardContent, CardHeader, CardTitle, EmptyNotice } from "../components/ui/primitives";

type LayerState = {
  stations: boolean;
  pm25Heat: boolean;
  pm10Heat: boolean;
  wind: boolean;
  temp: boolean;
  pbl: boolean;
  fires: boolean;
  transport: boolean;
};

export const GisMapPage: React.FC = () => {
  const mapElRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layerGroupRef = useRef<L.LayerGroup | null>(null);
  const [data, setData] = useState<GisPayload | null>(null);
  const [selected, setSelected] = useState<GisStation | null>(null);
  const [layers, setLayers] = useState<LayerState>({
    stations: true,
    pm25Heat: true,
    pm10Heat: false,
    wind: true,
    temp: false,
    pbl: false,
    fires: true,
    transport: true,
  });

  useEffect(() => {
    api.getGisAirQuality().then((res) => {
      setData(res);
      if (res.stations.length) setSelected(res.stations[0]);
    });
  }, []);

  useEffect(() => {
    if (!mapElRef.current || mapRef.current) return;
    const map = L.map(mapElRef.current, {
      center: [28.60, 77.22],
      zoom: 10,
      zoomControl: true,
    });
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 18,
      className: "dark-osm-tiles",
    }).addTo(map);
    layerGroupRef.current = L.layerGroup().addTo(map);
    mapRef.current = map;
    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    const group = layerGroupRef.current;
    if (!group || !data) return;
    group.clearLayers();

    // PM2.5 heatmap-style radial circles
    if (layers.pm25Heat) {
      data.stations.forEach((s) => {
        if (s.pm25 == null) return;
        const col = pm25Color(s.pm25);
        L.circle([s.latitude, s.longitude], {
          radius: Math.min(8500, Math.max(2800, s.pm25 * 28)),
          stroke: false,
          fillColor: col,
          fillOpacity: 0.20,
        }).addTo(group);
      });
    }

    // PM10 heatmap circles
    if (layers.pm10Heat) {
      data.stations.forEach((s) => {
        if (s.pm10 == null) return;
        L.circle([s.latitude, s.longitude], {
          radius: Math.min(10000, Math.max(3200, s.pm10 * 18)),
          stroke: true,
          color: "#fb923c",
          weight: 1,
          fillColor: "#fb923c",
          fillOpacity: 0.14,
        }).addTo(group);
      });
    }

    // PBL height rings
    if (layers.pbl) {
      data.stations.forEach((s) => {
        if (s.pbl_height_m == null) return;
        L.circle([s.latitude, s.longitude], {
          radius: 4200,
          color: s.pbl_height_m < 400 ? "#f472b6" : "#22d3ee",
          weight: 1.6,
          dashArray: "4 4",
          fillOpacity: 0.04,
        }).bindTooltip(`PBL: ${Math.round(s.pbl_height_m)} m`, { direction: "top" }).addTo(group);
      });
    }

    // Temperature labels
    if (layers.temp) {
      data.stations.forEach((s) => {
        if (s.temperature_c == null) return;
        L.marker([s.latitude + 0.015, s.longitude], {
          icon: L.divIcon({
            className: "",
            html: `<div style="background:rgba(15,23,42,0.88);border:1px solid #fbbf2466;color:#fde68a;font-size:10px;padding:1px 5px;border-radius:4px;font-family:monospace;white-space:nowrap;">${s.temperature_c.toFixed(1)}°C</div>`,
            iconSize: [42, 18],
          }),
        }).addTo(group);
      });
    }

    // Wind vector arrows (direction wind blows TO = from + 180)
    if (layers.wind) {
      const sampleCities = new Set<string>();
      data.stations.forEach((s) => {
        if (sampleCities.has(s.city) || s.wind_speed_ms == null || s.wind_direction_deg == null) return;
        sampleCities.add(s.city);
        const toDeg = (s.wind_direction_deg + 180) % 360;
        L.marker([s.latitude, s.longitude], {
          icon: L.divIcon({
            className: "",
            html: `<div style="transform:rotate(${toDeg}deg);color:#38bdf8;font-size:20px;line-height:1;text-shadow:0 0 8px rgba(56,189,248,0.8);" title="${s.wind_speed_ms.toFixed(1)} m/s">↑</div>`,
            iconSize: [20, 20],
            iconAnchor: [10, 10],
          }),
          interactive: false,
        }).addTo(group);
      });
    }

    // Regional transport vector (representative NW->SE or live Delhi wind corridor)
    if (layers.transport && data.stations[0]?.wind_direction_deg != null) {
      const wd = data.stations[0].wind_direction_deg;
      const rad = (wd * Math.PI) / 180;
      const startLat = 28.6139 + Math.cos(rad) * 0.45;
      const startLon = 77.2090 + Math.sin(rad) * 0.55;
      L.polyline(
        [
          [startLat, startLon],
          [28.6139, 77.2090],
        ],
        { color: "#38bdf8", weight: 2.5, dashArray: "8 6", opacity: 0.75 }
      )
        .bindTooltip("Upwind regional transport vector", { sticky: true })
        .addTo(group);
    }

    // Monitoring station markers
    if (layers.stations) {
      data.stations.forEach((s) => {
        const col = aqiColor(s.aqi);
        const marker = L.circleMarker([s.latitude, s.longitude], {
          radius: 8,
          fillColor: col,
          color: "#0f172a",
          weight: 2,
          fillOpacity: 0.95,
        });
        marker.bindPopup(
          `<div style="min-width:190px;font-size:12px;">
            <div style="font-weight:700;color:#f8fafc;">${s.name}</div>
            <div style="color:#94a3b8;font-size:11px;margin-bottom:6px;">${s.city} • ${s.agency}</div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:4px;font-family:monospace;font-size:11px;">
              <span>AQI: <b style="color:${col}">${fmtNum(s.aqi, 0)}</b></span>
              <span>PM2.5: <b>${fmtNum(s.pm25, 1)}</b></span>
              <span>PM10: <b>${fmtNum(s.pm10, 1)}</b></span>
              <span>O₃: <b>${fmtNum(s.o3, 1)}</b></span>
              <span>NOx: <b>${fmtNum(s.nox, 1)}</b></span>
              <span>PBL: <b>${fmtNum(s.pbl_height_m, 0)}m</b></span>
            </div>
            <div style="color:#64748b;font-size:10px;margin-top:6px;">${formatTimeIST(s.observed_at)} • ${s.source}</div>
          </div>`
        );
        marker.on("click", () => setSelected(s));
        marker.addTo(group);
      });
    }

    // Fire detection markers (if present)
    if (layers.fires && data.fires.length) {
      data.fires.forEach((f) => {
        L.circleMarker([f.latitude, f.longitude], {
          radius: Math.min(10, Math.max(4, Math.sqrt(f.frp_mw || 10))),
          fillColor: "#f97316",
          color: "#fef08a",
          weight: 1,
          fillOpacity: 0.85,
        })
          .bindPopup(
            `<div style="font-size:11px;"><b>Active Fire Detection (VIIRS)</b><br/>Region: ${f.state_region}<br/>FRP: ${f.frp_mw} MW<br/>${formatTimeIST(f.acq_datetime)}</div>`
          )
          .addTo(group);
      });
    }
  }, [data, layers]);

  const toggle = (k: keyof LayerState) => setLayers((prev) => ({ ...prev, [k]: !prev[k] }));

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 lg:grid-cols-4 gap-4">
        <div className="lg:col-span-3">
          <Card className="overflow-hidden">
            <div className="px-4 py-2.5 border-b border-slate-800 flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                {(data?.cities_covered || ["Delhi", "Noida", "Greater Noida", "Ghaziabad", "Gurugram", "Faridabad"]).map(
                  (city) => (
                    <Badge key={city} variant="slate">{city}</Badge>
                  )
                )}
              </div>
              <Badge variant="cyan">{data?.station_count || 0} verified stations</Badge>
            </div>
            <div ref={mapElRef} className="w-full h-[520px] z-10" />
          </Card>
        </div>

        {/* Layer Controls + Selected Station */}
        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Map Layers</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-xs">
              {(
                [
                  ["stations", "CPCB / NCR Stations (AQI)"],
                  ["pm25Heat", "PM2.5 Distribution Field"],
                  ["pm10Heat", "PM10 Distribution Field"],
                  ["wind", "Wind Vectors (speed/dir)"],
                  ["temp", "Temperature Labels (°C)"],
                  ["pbl", "PBL Height Rings (m)"],
                  ["transport", "Regional Transport Corridor"],
                  ["fires", `VIIRS Active Fires (${data?.fires.length || 0})`],
                ] as Array<[keyof LayerState, string]>
              ).map(([key, label]) => (
                <label
                  key={key}
                  className="flex items-center justify-between gap-2 px-2.5 py-2 rounded-lg bg-navy-950/70 border border-slate-800/80 cursor-pointer hover:border-slate-700"
                >
                  <span className="text-slate-200">{label}</span>
                  <input
                    type="checkbox"
                    checked={layers[key]}
                    onChange={() => toggle(key)}
                    className="accent-cyan-400 w-3.5 h-3.5"
                  />
                </label>
              ))}
            </CardContent>
          </Card>

          {selected && (
            <Card>
              <CardHeader>
                <CardTitle>{selected.name}</CardTitle>
                <Badge variant="cyan">{selected.agency}</Badge>
              </CardHeader>
              <CardContent className="space-y-2 text-xs">
                <div className="text-slate-400">
                  {selected.city}, {selected.state} •{" "}
                  <span className="font-mono">
                    {selected.latitude.toFixed(4)}°N, {selected.longitude.toFixed(4)}°E
                  </span>
                </div>
                <div className="grid grid-cols-2 gap-2 font-mono">
                  <div className="bg-navy-950 rounded-lg p-2 border border-slate-800">
                    <div className="text-[10px] text-slate-400">AQI</div>
                    <div className="text-sm font-bold" style={{ color: aqiColor(selected.aqi) }}>
                      {fmtNum(selected.aqi, 0)} ({selected.aqi_category})
                    </div>
                  </div>
                  <div className="bg-navy-950 rounded-lg p-2 border border-slate-800">
                    <div className="text-[10px] text-slate-400">PM2.5</div>
                    <div className="text-sm font-bold text-rose-300">{fmtNum(selected.pm25, 1)} µg/m³</div>
                  </div>
                  <div className="bg-navy-950 rounded-lg p-2 border border-slate-800">
                    <div className="text-[10px] text-slate-400">PM10</div>
                    <div className="text-sm font-bold text-orange-300">{fmtNum(selected.pm10, 1)} µg/m³</div>
                  </div>
                  <div className="bg-navy-950 rounded-lg p-2 border border-slate-800">
                    <div className="text-[10px] text-slate-400">PBL Height</div>
                    <div className="text-sm font-bold text-cyan-300">{fmtNum(selected.pbl_height_m, 0)} m</div>
                  </div>
                </div>
                <div className="text-[10px] text-slate-400">
                  Updated: {formatTimeIST(selected.observed_at)} • Source: {selected.source}
                </div>
              </CardContent>
            </Card>
          )}

          {data && data.fires.length === 0 && (
            <EmptyNotice
              title="No active fire detections loaded"
              body="Configure NASA_FIRMS_MAP_KEY in .env to overlay real-time VIIRS satellite hotspots. No synthetic fire markers are displayed."
            />
          )}
        </div>
      </div>
    </div>
  );
};
