import {useState} from 'react'
import AudioQuality from './AudioQuality'
import {LoaderCircle, WandSparkles} from 'lucide-react'
import {api, type Cleanup, type Job} from './api'

export function CleanupSelect({value,onChange,label='Noise reduction'}:{value:Cleanup;onChange:(value:Cleanup)=>void;label?:string}){
  return <label className="field-label">{label}<select aria-label={label} value={value} onChange={e=>onChange(e.target.value as Cleanup)}><option value="balanced">Balanced · preserve voice detail</option><option value="strong">Strong · more noise reduction</option><option value="off">Off</option></select></label>
}

export default function AudioCleanup({job,onJob,onUpdated}:{job:Job;onJob:(job:Job)=>void;onUpdated:()=>void}){
  const [level,setLevel]=useState<'balanced'|'strong'>('balanced'),[busy,setBusy]=useState(false),[error,setError]=useState('')
  async function clean(){
    setBusy(true);setError('')
    try{onJob(await api<Job>(`/jobs/${job.id}/cleanup`,'POST',{cleanup:level}));onUpdated()}
    catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  return <div className="audio-cleanup">
    {job.is_preview&&<p className="preview-note">Preview · first chunk only. Your full script is saved for the final render.</p>}
    <AudioQuality key={`${job.id}-${job.settings.seed}`} job={job}/>
    <div className="audio-cleanup-controls"><label className="field-label">Cleanup strength<select aria-label="Cleanup strength" disabled={busy} value={level} onChange={e=>setLevel(e.target.value as 'balanced'|'strong')}><option value="balanced">Balanced</option><option value="strong">Strong</option></select></label><button className="button secondary" disabled={busy} onClick={()=>void clean()}>{busy?<LoaderCircle size={16} className="spin"/>:<WandSparkles size={16}/>} {busy?'Preparing cleaned take…':'Clean up audio'}</button></div>
    <p className="hint">Creates a separate take from saved speech, without generating the voice again. Strong cleanup can soften breaths and consonants.</p>
    {job.cleaned_from&&<details><summary>Compare before cleanup</summary><audio controls aria-label="Before audio cleanup" src={`/api/jobs/${job.id}/before-cleanup`}/><a className="text-button" href={`/api/jobs/${job.id}/before-cleanup?download=true`} download>Download previous WAV</a></details>}
    {error&&<p role="alert" className="warning">{error}</p>}
  </div>
}
