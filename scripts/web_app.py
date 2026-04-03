#!/usr/bin/env python3
"""
Flight search web interface using fli + FastAPI.
Run: python3 scripts/web_app.py
Then open: http://localhost:8000
"""

import json
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

from fli.models import (
    Airport,
    FlightSearchFilters,
    FlightSegment,
    MaxStops,
    PassengerInfo,
    SeatType,
    SortBy,
)
from fli.search import SearchFlights

# Build airport list once at startup
AIRPORTS = sorted([e.name for e in Airport])


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield


app = FastAPI(title="Flight Search", lifespan=lifespan)

HTML = """<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Uçuş Arama</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; background: #0f172a; color: #e2e8f0; min-height: 100vh; }
  .container { max-width: 900px; margin: 0 auto; padding: 2rem 1rem; }
  h1 { text-align: center; font-size: 2rem; font-weight: 700; margin-bottom: 0.5rem; background: linear-gradient(135deg, #38bdf8, #818cf8); -webkit-background-clip: text; -webkit-text-fill-color: transparent; }
  .subtitle { text-align: center; color: #94a3b8; margin-bottom: 2rem; font-size: 0.9rem; }
  .card { background: #1e293b; border-radius: 16px; padding: 2rem; border: 1px solid #334155; }
  .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 1rem; }
  .grid-3 { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 1rem; }
  .field { display: flex; flex-direction: column; gap: 0.4rem; }
  label { font-size: 0.8rem; font-weight: 600; color: #94a3b8; text-transform: uppercase; letter-spacing: 0.05em; }
  input, select { background: #0f172a; border: 1px solid #334155; border-radius: 8px; padding: 0.65rem 0.85rem; color: #e2e8f0; font-size: 0.95rem; width: 100%; outline: none; transition: border-color 0.2s; }
  input:focus, select:focus { border-color: #38bdf8; }
  .airport-input-wrap { position: relative; }
  .airport-suggestions { position: absolute; top: 100%; left: 0; right: 0; background: #1e293b; border: 1px solid #334155; border-top: none; border-radius: 0 0 8px 8px; max-height: 180px; overflow-y: auto; z-index: 100; display: none; }
  .airport-suggestions div { padding: 0.5rem 0.85rem; cursor: pointer; font-size: 0.9rem; }
  .airport-suggestions div:hover { background: #334155; }
  .btn { margin-top: 1.5rem; width: 100%; padding: 0.85rem; background: linear-gradient(135deg, #38bdf8, #818cf8); border: none; border-radius: 8px; color: #0f172a; font-size: 1rem; font-weight: 700; cursor: pointer; transition: opacity 0.2s; }
  .btn:hover { opacity: 0.9; }
  .btn:disabled { opacity: 0.5; cursor: not-allowed; }
  .results { margin-top: 1.5rem; display: flex; flex-direction: column; gap: 0.75rem; }
  .flight-card { background: #0f172a; border: 1px solid #334155; border-radius: 12px; padding: 1.25rem 1.5rem; display: flex; justify-content: space-between; align-items: center; gap: 1rem; }
  .flight-main { flex: 1; }
  .flight-route { display: flex; align-items: center; gap: 0.75rem; font-size: 1.1rem; font-weight: 600; }
  .arrow { color: #38bdf8; }
  .flight-info { display: flex; gap: 1.5rem; margin-top: 0.5rem; font-size: 0.82rem; color: #94a3b8; }
  .flight-price { font-size: 1.5rem; font-weight: 700; color: #38bdf8; white-space: nowrap; }
  .legs { margin-top: 0.6rem; font-size: 0.82rem; color: #64748b; display: flex; flex-direction: column; gap: 0.2rem; }
  .leg { display: flex; align-items: center; gap: 0.5rem; }
  .badge { background: #1e293b; border: 1px solid #334155; border-radius: 4px; padding: 0.1rem 0.4rem; font-size: 0.75rem; }
  .spinner { display: none; text-align: center; padding: 2rem; color: #94a3b8; }
  .error { color: #f87171; background: #1e293b; border: 1px solid #dc2626; border-radius: 8px; padding: 1rem; margin-top: 1rem; }
  .empty { text-align: center; padding: 2rem; color: #64748b; }
  .count { color: #94a3b8; font-size: 0.85rem; margin-bottom: 0.5rem; }
  @media (max-width: 600px) { .grid, .grid-3 { grid-template-columns: 1fr; } .flight-card { flex-direction: column; align-items: flex-start; } }
</style>
</head>
<body>
<div class="container">
  <h1>✈ Uçuş Arama</h1>
  <p class="subtitle">Google Flights verilerini kullanan arama aracı</p>

  <div class="card">
    <div class="grid">
      <div class="field">
        <label>Kalkış Havalimanı</label>
        <div class="airport-input-wrap">
          <input id="dep" type="text" placeholder="IST, JFK, LHR..." autocomplete="off" oninput="filterAirports('dep')" onblur="hideSuggestions('dep', 200)">
          <div class="airport-suggestions" id="dep-suggestions"></div>
        </div>
      </div>
      <div class="field">
        <label>Varış Havalimanı</label>
        <div class="airport-input-wrap">
          <input id="arr" type="text" placeholder="LHR, CDG, DXB..." autocomplete="off" oninput="filterAirports('arr')" onblur="hideSuggestions('arr', 200)">
          <div class="airport-suggestions" id="arr-suggestions"></div>
        </div>
      </div>
    </div>

    <div class="grid" style="margin-top:1rem">
      <div class="field">
        <label>Tarih</label>
        <input id="date" type="date">
      </div>
      <div class="field">
        <label>Yolcu Sayısı</label>
        <input id="passengers" type="number" value="1" min="1" max="9">
      </div>
    </div>

    <div class="grid-3" style="margin-top:1rem">
      <div class="field">
        <label>Kabin Sınıfı</label>
        <select id="seat">
          <option value="ECONOMY">Economy</option>
          <option value="PREMIUM_ECONOMY">Premium Economy</option>
          <option value="BUSINESS">Business</option>
          <option value="FIRST">First</option>
        </select>
      </div>
      <div class="field">
        <label>Aktarma</label>
        <select id="stops">
          <option value="ANY">Hepsi</option>
          <option value="NON_STOP">Direkt</option>
          <option value="ONE_STOP_OR_FEWER">Max 1 aktarma</option>
          <option value="TWO_OR_FEWER_STOPS">Max 2 aktarma</option>
        </select>
      </div>
      <div class="field">
        <label>Sıralama</label>
        <select id="sort">
          <option value="CHEAPEST">En ucuz</option>
          <option value="DURATION">En kısa süre</option>
          <option value="DEPARTURE_TIME">Kalkış saati</option>
          <option value="ARRIVAL_TIME">Varış saati</option>
        </select>
      </div>
    </div>

    <button class="btn" id="searchBtn" onclick="search()">Uçuş Ara</button>
  </div>

  <div class="spinner" id="spinner">Aranıyor...</div>
  <div id="results"></div>
</div>

<script>
const AIRPORTS = __AIRPORTS__;

// Set default date to tomorrow
const tomorrow = new Date();
tomorrow.setDate(tomorrow.getDate() + 1);
document.getElementById('date').value = tomorrow.toISOString().split('T')[0];

function filterAirports(id) {
  const input = document.getElementById(id);
  const val = input.value.toUpperCase().trim();
  const box = document.getElementById(id + '-suggestions');
  if (!val || val.length < 1) { box.style.display = 'none'; return; }
  const matches = AIRPORTS.filter(a => a.startsWith(val)).slice(0, 8);
  if (!matches.length) { box.style.display = 'none'; return; }
  box.innerHTML = matches.map(a => `<div onclick="selectAirport('${id}','${a}')">${a}</div>`).join('');
  box.style.display = 'block';
}

function selectAirport(id, code) {
  document.getElementById(id).value = code;
  document.getElementById(id + '-suggestions').style.display = 'none';
}

function hideSuggestions(id, delay) {
  setTimeout(() => { document.getElementById(id + '-suggestions').style.display = 'none'; }, delay);
}

function formatDuration(mins) {
  if (!mins) return '';
  return Math.floor(mins/60) + 's ' + String(mins%60).padStart(2,'0') + 'dk';
}

function formatTime(dt) {
  if (!dt) return '';
  const d = new Date(dt);
  return d.toLocaleTimeString('tr-TR', {hour:'2-digit', minute:'2-digit'});
}

async function search() {
  const dep = document.getElementById('dep').value.trim().toUpperCase();
  const arr = document.getElementById('arr').value.trim().toUpperCase();
  const date = document.getElementById('date').value;
  const passengers = parseInt(document.getElementById('passengers').value) || 1;
  const seat = document.getElementById('seat').value;
  const stops = document.getElementById('stops').value;
  const sort = document.getElementById('sort').value;

  if (!dep || !arr || !date) { alert('Kalkış, varış ve tarih zorunludur.'); return; }

  document.getElementById('searchBtn').disabled = true;
  document.getElementById('spinner').style.display = 'block';
  document.getElementById('results').innerHTML = '';

  try {
    const res = await fetch('/search', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({dep, arr, date, passengers, seat, stops, sort})
    });
    const data = await res.json();
    renderResults(data, dep, arr);
  } catch(e) {
    document.getElementById('results').innerHTML = `<div class="error">Bağlantı hatası: ${e.message}</div>`;
  } finally {
    document.getElementById('searchBtn').disabled = false;
    document.getElementById('spinner').style.display = 'none';
  }
}

function renderResults(data, dep, arr) {
  const el = document.getElementById('results');
  if (data.error) { el.innerHTML = `<div class="error">${data.error}</div>`; return; }
  if (!data.flights || !data.flights.length) { el.innerHTML = '<div class="empty">Uçuş bulunamadı.</div>'; return; }

  const flights = data.flights;
  let html = `<div class="count">${flights.length} uçuş bulundu</div><div class="results">`;

  for (const f of flights) {
    const price = f.price ? '$' + f.price : 'N/A';
    const dur = formatDuration(f.duration);
    let legsHtml = '';
    if (f.legs && f.legs.length) {
      legsHtml = '<div class="legs">' + f.legs.map(l => {
        const dep_t = formatTime(l.departure_datetime);
        const arr_t = formatTime(l.arrival_datetime);
        const stops = l.stops ? `<span class="badge">${l.stops} aktarma</span>` : '<span class="badge">Direkt</span>';
        return `<div class="leg">${l.airline || ''} ${l.flight_number || ''} &nbsp;${l.departure_airport || ''} ${dep_t} → ${l.arrival_airport || ''} ${arr_t} &nbsp;${stops}</div>`;
      }).join('') + '</div>';
    }
    html += `
      <div class="flight-card">
        <div class="flight-main">
          <div class="flight-route">
            <span>${dep}</span><span class="arrow">→</span><span>${arr}</span>
            ${dur ? `<span style="color:#94a3b8;font-size:0.85rem;font-weight:400">${dur}</span>` : ''}
          </div>
          ${legsHtml}
        </div>
        <div class="flight-price">${price}</div>
      </div>`;
  }
  html += '</div>';
  el.innerHTML = html;
}
</script>
</body>
</html>
""".replace("__AIRPORTS__", json.dumps(AIRPORTS))


class SearchRequest(BaseModel):
    dep: str
    arr: str
    date: str
    passengers: int = 1
    seat: str = "ECONOMY"
    stops: str = "ANY"
    sort: str = "CHEAPEST"


@app.get("/", response_class=HTMLResponse)
async def index():
    return HTML


@app.post("/search")
async def search(req: SearchRequest):
    seat_map = {
        "ECONOMY": SeatType.ECONOMY,
        "PREMIUM_ECONOMY": SeatType.PREMIUM_ECONOMY,
        "BUSINESS": SeatType.BUSINESS,
        "FIRST": SeatType.FIRST,
    }
    stops_map = {
        "ANY": MaxStops.ANY,
        "NON_STOP": MaxStops.NON_STOP,
        "ONE_STOP_OR_FEWER": MaxStops.ONE_STOP_OR_FEWER,
        "TWO_OR_FEWER_STOPS": MaxStops.TWO_OR_FEWER_STOPS,
    }
    sort_map = {
        "CHEAPEST": SortBy.CHEAPEST,
        "DURATION": SortBy.DURATION,
        "DEPARTURE_TIME": SortBy.DEPARTURE_TIME,
        "ARRIVAL_TIME": SortBy.ARRIVAL_TIME,
    }

    try:
        dep_airport = Airport[req.dep.upper()]
    except KeyError:
        return JSONResponse({"error": f"Geçersiz kalkış havalimanı kodu: {req.dep}"})

    try:
        arr_airport = Airport[req.arr.upper()]
    except KeyError:
        return JSONResponse({"error": f"Geçersiz varış havalimanı kodu: {req.arr}"})

    seat_type = seat_map.get(req.seat, SeatType.ECONOMY)
    max_stops = stops_map.get(req.stops, MaxStops.ANY)
    sort_by = sort_map.get(req.sort, SortBy.CHEAPEST)

    segment = FlightSegment(
        departure_airport=[[dep_airport, 0]],
        arrival_airport=[[arr_airport, 0]],
        travel_date=req.date,
    )

    filters = FlightSearchFilters(
        passenger_info=PassengerInfo(adults=req.passengers),
        flight_segments=[segment],
        seat_type=seat_type,
        stops=max_stops,
        sort_by=sort_by,
    )

    try:
        results = SearchFlights().search(filters)
    except Exception as e:
        return JSONResponse({"error": str(e)})

    if not results:
        return JSONResponse({"flights": []})

    flights = []
    for f in results:
        legs = []
        if hasattr(f, "legs") and f.legs:
            for leg in f.legs:
                legs.append({
                    "airline": getattr(leg, "airline", None),
                    "flight_number": getattr(leg, "flight_number", None),
                    "departure_airport": str(getattr(leg, "departure_airport", "")),
                    "arrival_airport": str(getattr(leg, "arrival_airport", "")),
                    "departure_datetime": str(getattr(leg, "departure_datetime", "") or ""),
                    "arrival_datetime": str(getattr(leg, "arrival_datetime", "") or ""),
                    "stops": getattr(leg, "stops", 0),
                })
        flights.append({
            "price": getattr(f, "price", None),
            "duration": getattr(f, "duration", None),
            "legs": legs,
        })

    return JSONResponse({"flights": flights})


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
