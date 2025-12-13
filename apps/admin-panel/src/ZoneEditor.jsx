import React, {useEffect, useRef, useState} from 'react'
import { MapContainer, TileLayer } from 'react-leaflet'
import 'leaflet/dist/leaflet.css'
// react-leaflet-draw components
import { EditControl } from 'react-leaflet-draw'
import 'leaflet-draw/dist/leaflet.draw.css'

export default function ZoneEditor(){
  const mapRef = useRef(null)
  const [basePrice, setBasePrice] = useState(0)
  const [priceKm, setPriceKm] = useState(0)
  const [priceMin, setPriceMin] = useState(0)
  const [zones, setZones] = useState([])

  useEffect(()=>{ fetchZones() }, [])

  async function fetchZones(){
    try{
      const res = await fetch('http://localhost:8080/orders/zones')
      const data = await res.json()
      setZones(Array.isArray(data)?data:[])
    }catch(e){ console.error('fetchZones', e) }
  }

  function _onCreated(e){
    // e.layer.toGeoJSON()
    const layer = e.layer
    const geo = layer.toGeoJSON()
    const payload = {
      name: `zone-${Date.now()}`,
      polygon: geo.geometry,
      base_price: Number(basePrice)||0,
      price_per_km: Number(priceKm)||0,
      price_per_min: Number(priceMin)||0
    }
    saveZone(payload)
  }

  async function saveZone(payload){
    try{
      const res = await fetch('http://localhost:8080/orders/zones', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(payload)})
      if(!res.ok) throw new Error('Failed to save zone')
      await fetchZones()
      alert('Zone saved')
    }catch(e){ console.error('saveZone', e); alert('Error saving zone') }
  }

  return (
    <div style={{display:'flex', gap:12}}>
      <div style={{flex:1}}>
        <div style={{marginBottom:8}}>
          <label>Base price: <input type="number" value={basePrice} onChange={e=>setBasePrice(e.target.value)} /></label>
          <label style={{marginLeft:8}}>Price / km: <input type="number" value={priceKm} onChange={e=>setPriceKm(e.target.value)} /></label>
          <label style={{marginLeft:8}}>Price / min: <input type="number" value={priceMin} onChange={e=>setPriceMin(e.target.value)} /></label>
        </div>
        <div style={{height:'60vh'}}>
          <MapContainer center={[55.75,37.61]} zoom={12} style={{height:'100%'}} ref={mapRef}>
            <TileLayer url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
            <EditControl
              position="topright"
              onCreated={_onCreated}
              draw={{ rectangle:false, circle:false, circlemarker:false, marker:false, polyline:false }}
            />
          </MapContainer>
        </div>
      </div>
      <div style={{width:360}}>
        <h4>Existing Zones</h4>
        <table style={{width:'100%',borderCollapse:'collapse'}}>
          <thead><tr><th>Name</th><th>Base</th><th>Per km</th></tr></thead>
          <tbody>
            {zones.map(z=> (
              <tr key={z.id}><td style={{padding:6}}>{z.name}</td><td style={{padding:6}}>{z.base_price}</td><td style={{padding:6}}>{z.price_per_km}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
