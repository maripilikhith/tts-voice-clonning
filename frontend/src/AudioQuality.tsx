import {useState} from 'react'
import {api,type AudioMetrics,type Job} from './api'

export default function AudioQuality({job}:{job:Job}){
  const [metrics,setMetrics]=useState<AudioMetrics|undefined>(job.audio_metrics),[busy,setBusy]=useState(false),[error,setError]=useState('')
  async function measure(){setBusy(true);setError('');try{setMetrics(await api<AudioMetrics>(`/jobs/${job.id}/quality`))}catch(e){setError((e as Error).message)}finally{setBusy(false)}}
  const value=(n:number|null|undefined,unit:string)=>n==null?'—':`${n.toFixed(1)} ${unit}`
  return <details className="audio-quality"><summary>Export quality {job.is_preview?'· first-chunk preview':''}</summary>
    <p className="hint">{job.settings.engine==='volt'?'Volt':'Classic'} · {job.settings.cleanup||'off'} cleanup · {job.settings.normalize?'Loudness leveling enabled':'Original loudness'}{job.is_preview?' · Preview only: generate the full script when you are happy with this take.':''}</p>
    {!metrics&&<button className="button secondary" disabled={busy} onClick={()=>void measure()}>{busy?'Measuring…':'Measure audio levels'}</button>}
    {metrics&&<><dl className="quality-metrics"><div><dt>Loudness</dt><dd>{value(metrics.integrated_lufs,'LUFS')}</dd></div><div><dt>True peak</dt><dd>{value(metrics.true_peak_dbtp,'dBTP')}</dd></div><div><dt>WAV format</dt><dd>{metrics.sample_rate/1000} kHz · {metrics.bit_depth==='PCM_24'?'24-bit':metrics.bit_depth}</dd></div></dl>{metrics.warnings.map(w=><p className="warning" key={w}>{w}</p>)}<p className="hint">Technical measurements do not rate pronunciation or naturalness. Listen through before publishing. Leveling aims for −16 LUFS while limiting gain and preserving peak headroom, so quieter results can be intentional.</p></>}
    {error&&<p role="alert" className="warning">{error}</p>}
  </details>
}
