import React, { useEffect, useRef, useState } from "react";
import L from "leaflet";
import { api } from "../lib/api";
import type { PlumePayload } from "../types";
import { fmtNum, formatTimeIST } from "../lib/aqi";
import { Badge, Card, CardContent, CardHeader, CardTitle, EmptyNotice, MetricTile } from "../components/ui/primitives";

export const PlumePage: React.FC = () => {
  const mapElRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layerRef = useRef<L.LayerGroup | null>(null);
  const [data, setData] = useState<PlumePayload | null>(null);

  useEffect(() => {
    api.getPlumes().then(setData).catch(() => {});
  }, []);

  useEffect(() => {
    if (!mapElRef.current || mapRef.current) return;
    const map = L.map(mapElRef.current, { center: [29.5, 76.2], zoom: 7 });
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 16,
      className: "dark-osm-tiles",
    }).addTo(map);
    layerRef.current = L.layerGroup().addTo(map);
    mapRef.current = map;
    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    const group = layerRef.current;
    if (!group || !data) return;
    group.clearLayers();

    // Delhi NCR marker
    L.circleMarker([28.6139, 77.2090], {
      radius: 9,
      fillColor: "#22d3ee",
      color: "#0f172a",
      weight: 2,
      fillOpacity: 0.95,
    })
      .bindPopup("<b>Delhi NCR Receptor Center</b>")
      .addTo(group);

    // Transport corridor polyline from upwind direction
    if (data.transport_corridor.length > 1) {
      L.polyline(
        data.transport_corridor.map((p) => [p.latitude, p.longitude] as [number, number]),
        { color: "#38bdf8", weight: 2.8, dashArray: "8 6", opacity: 0.85 }
      )
        .bindTooltip(`24h synoptic transport vector (${data.meteorology.wind_speed_ms} m/s)`)
        .addTo(group);
    }

    // Modeled Gaussian-advection plume cones + fire origins
    data.plumes.forEach((p) => {
      L.polygon(p.polygon, {
        color: p.aligned_toward_delhi ? "#f97316" : "#fbbf24",
        weight: 1,
        fillColor: p.aligned_toward_delhi ? "#ef4444" : "#f59e0b",
        fillOpacity: p.aligned_toward_delhi ? 0.22 : 0.12,
      })
        .bindPopup(
          `<div style="font-size:11px;"><b>Modeled Plume Footprint</b><br/>Region: ${p.region}<br/>FRP: ${p.frp_mw} MW<br/>Aligned to Delhi: ${p.aligned_toward_delhi ? "Yes" : "No"}<br/>ETA: ${p.estimated_arrival_hours ? p.estimated_arrival_hours + " h" : "—"}</div>`
        )
        .addTo(group);

      L.circleMarker([p.origin.latitude, p.origin.longitude], {
        radius: 5,
        fillColor: "#fb923c",
        color: "#fef08a",
        weight: 1,
        fillOpacity: 0.95,
      }).addTo(group);
    });
  }, [data]);

  return (
    <div className="space-y-4">
      <EmptyNotice
        tone="warn"
        title="Scientific Attribution Disclaimer"
        body={
          data?.disclaimer ||
          "Detected satellite fires, modeled plume dispersion footprints, and observed Delhi NCR PM2.5 are strictly separated. Fire detections do NOT by themselves prove causation."
        }
      />

      {data && !data.firms_configured && (
        <EmptyNotice
          title="NASA FIRMS VIIRS Key Not Configured"
          body="No active fire detections are fabricated. Obtain a free MAP_KEY from https://firms.modaps.eosdis.nasa.gov/api/area/ and set NASA_FIRMS_MAP_KEY in .env to ingest live Punjab/Haryana/UP active fire hotspots. The current upwind synoptic transport corridor is shown using live wind data."
        />
      )}

      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
        <MetricTile label="Active Fires" value={String(data?.fire_count_total ?? 0)} sub="VIIRS detections" accent="#fb923c" />
        <MetricTile label="Aligned to Delhi" value={String(data?.fire_count_aligned_delhi ?? 0)} sub="±35° wind sector" accent="#f87171" />
        <MetricTile label="Exposure Index" value={fmtNum(data?.exposure_score, 1)} unit="/100" sub={data?.exposure_band || ""} accent="#fbbf24" />
        <MetricTile label="Transport Vector" value={`${fmtNum(data?.meteorology.wind_speed_ms, 1)}`} unit="m/s" sub={`To ${fmtNum(data?.meteorology.transport_to_deg, 0)}°`} accent="#38bdf8" />
        <MetricTile label="Obs. Delhi PM2.5" value={fmtNum(data?.observed_delhi_pm25_ugm3, 1)} unit="µg/m³" sub="Receptor site" accent="#22d3ee" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2">
          <Card className="overflow-hidden">
            <CardHeader>
              <CardTitle>Regional Fire Detections & Gaussian-Advection Plume Map</CardTitle>
              <Badge variant="cyan">{data?.model_type || "gaussian_advection"}</Badge>
            </CardHeader>
            <div ref={mapElRef} className="w-full h-[460px] z-10" />
          </Card>
        </div>

        <Card>
          <CardHeader>
            <CardTitle>Detected Plume Sources ({data?.plumes.length || 0})</CardTitle>
          </CardHeader>
          <CardContent className="max-h-[450px] overflow-y-auto space-y-2 text-xs">
            {data?.plumes.length ? (
              data.plumes.map((p) => (
                <div key={p.id} className="rounded-lg bg-navy-950 border border-slate-800 p-2.5">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-100">{p.region}</span>
                    <Badge variant={p.aligned_toward_delhi ? "red" : "slate"}>
                      {p.aligned_toward_delhi ? "Upwind" : "Off-axis"}
                    </Badge>
                  </div>
                  <div className="mt-1 font-mono text-[11px] text-slate-400 flex justify-between">
                    <span>FRP: {p.frp_mw} MW</span>
                    <span>{p.distance_to_delhi_km} km</span>
                    <span>ETA: {p.estimated_arrival_hours ? `${p.estimated_arrival_hours}h` : "—"}</span>
                  </div>
                  <div className="text-[10px] text-slate-500 mt-0.5">{formatTimeIST(p.acq_datetime)}</div>
                </div>
              ))
            ) : (
              <div className="text-slate-400 text-xs py-6 text-center">
                No satellite fire records currently stored. Live synoptic transport vector is still rendered on the map using live wind data ({data?.wind_source || "open_meteo"}).
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
};
