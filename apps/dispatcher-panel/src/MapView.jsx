import React, {useEffect, useState, useRef} from 'react'
import { MapContainer, TileLayer, Marker, Popup } from 'react-leaflet'
import 'leaflet/dist/leaflet.css'

export default function MapView(){
  const [drivers, setDrivers] = useState([])
  const timerRef = useRef(null)

  useEffect(()=>{
    fetchDrivers()
    timerRef.current = setInterval(fetchDrivers, 5000)
    return ()=> clearInterval(timerRef.current)
  }, [])

  async function fetchDrivers(){
    try{
      // Use gateway endpoint; adjust path if needed
      const res = await fetch('http://localhost:8080/drivers/nearby?lat=55.75&lon=37.61&radius_km=10')
      const data = await res.json()
      setDrivers(Array.isArray(data)?data:[])
    }catch(e){ console.error('fetchDrivers', e) }
  }

  return (
    <div style={{height:'80vh'}}>
      <MapContainer center={[55.75,37.61]} zoom={12} style={{height:'100%'}}>
        <TileLayer url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
        {drivers.map(d=> (
          <Marker key={d.driver_id||Math.random()} position={[d.latitude,d.longitude]}>
            <Popup>Driver {d.driver_id}</Popup>
          </Marker>
        ))}
      </MapContainer>
    </div>
  )
}
