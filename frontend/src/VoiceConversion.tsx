import {useEffect, useRef, useState} from 'react'
import {AudioLines, Check, FileAudio, LoaderCircle, Mic2, Upload, X} from 'lucide-react'
import AudioPlayer from './AudioPlayer'
import AudioCleanup,{CleanupSelect} from './AudioCleanup'
import {activeStates, api, formatTime, type Health, type Job, type Profile, type Cleanup} from './api'

type Props = {profiles:Profile[]; selected:string; onSelect:(id:string)=>void; health:Health|null;
  job:Job|null; onJob:(job:Job|null)=>void; onUpdated:()=>void; onVoices:()=>void}

export default function VoiceConversion({profiles,selected,onSelect,health,job,onJob,onUpdated,onVoices}:Props){
  const [cleanup,setCleanup]=useState<Cleanup>('balanced')
  const [file,setFile]=useState<File|null>(null),[preview,setPreview]=useState('')
  const [busy,setBusy]=useState(false),[error,setError]=useState(''),[previewError,setPreviewError]=useState(false)
  const input=useRef<HTMLInputElement>(null)
  const active=!!job&&activeStates.includes(job.status)
  const ready=health?.models?.conversion?.downloaded??false
  const profile=profiles.find(p=>p.id===selected)
  const callbacks=useRef({onJob,onUpdated});callbacks.current={onJob,onUpdated}
  useEffect(()=>{
    setPreviewError(false)
    if(!file){setPreview('');return}
    const url=URL.createObjectURL(file);setPreview(url)
    return()=>URL.revokeObjectURL(url)
  },[file])
  useEffect(()=>{
    if(!job||!active)return
    let alive=true,inFlight=false
    const tick=async()=>{
      if(inFlight)return
      inFlight=true
      try{
        const next=await api<Job>(`/jobs/${job.id}`)
        if(alive){callbacks.current.onJob(next);if(!activeStates.includes(next.status)){setError('');callbacks.current.onUpdated()}}
      }catch{if(alive)setError('Connection lost. Saved segments are kept; polling will retry when the server returns.')}
      finally{inFlight=false}
    }
    const timer=setInterval(tick,1200)
    return()=>{alive=false;clearInterval(timer)}
  },[job?.id,active])
  function choose(next:File|undefined){
    if(!next||active||busy)return
    setError('')
    if(next.size>100*1024*1024){setError('Choose a reference file smaller than 100 MB.');return}
    if(!/\.(mp3|wav|m4a|flac|ogg|mp4|mov|mkv|webm)$/i.test(next.name)){
      setError('Choose MP3, WAV, M4A, FLAC, OGG, MP4, MOV, MKV or WebM.');return
    }
    setFile(next)
  }
  async function run(action:()=>Promise<Job>){
    setBusy(true);setError('')
    try{onJob(await action());onUpdated()}catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  function convert(){
    if(!file||!profile)return
    const body=new FormData();body.append('file',file);body.append('profile_id',profile.id);body.append('cleanup',cleanup)
    void run(()=>api<Job>('/conversions','POST',body))
  }
  const status=job?.cleaned_from&&active?(job.status==='queued'?'Waiting to clean your saved audio…':'Cleaning saved speech and smoothing the output…'):job?.status==='queued'?'Waiting for the local worker…':job?.status==='loading'?'Loading the voice conversion model…':job?.status==='assembling'?'Restoring pauses and preparing your audio…':job?.status==='cancelling'?'Finishing the current segment before stopping…':`Converting segment ${Math.min((job?.completed_chunks||0)+1,job?.total_chunks||1)} of ${job?.total_chunks||1}`
  return <section className="conversion-page">
    <div className="page-heading"><div><div className="eyebrow"><span/>FOLLOW THE ORIGINAL PERFORMANCE</div><h1>Same delivery. <span>Your voice.</span></h1><p>Use a spoken recording as the guide for the words, pronunciation and pauses.</p></div></div>
    <div className="conversion-grid">
      <section className="card conversion-card">
        <h2><FileAudio size={20}/>Reference audio or video</h2>
        <p>Upload the narration you want to follow. A video’s audio track becomes the reference.</p>
        <input ref={input} type="file" className="sr-only" aria-label="Reference audio or video" accept=".mp3,.wav,.m4a,.flac,.ogg,.mp4,.mov,.mkv,.webm" disabled={busy||active} onChange={e=>{choose(e.target.files?.[0]);e.target.value=''}}/>
        <button type="button" className="conversion-upload" disabled={busy||active} onClick={()=>input.current?.click()}
          onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();choose(e.dataTransfer.files[0])}}>
          <Upload size={28}/><strong>{file?file.name:'Choose or drop a reference file'}</strong>
          <span>MP3, WAV, M4A, FLAC, OGG · MP4, MOV, MKV, WebM</span><small>Up to 100 MB and 10 minutes · one clear speaker</small>
        </button>
        {file&&<div className="conversion-preview"><div><strong>Original performance</strong><button className="icon-button" aria-label="Remove reference file" disabled={active||busy} onClick={()=>setFile(null)}><X size={17}/></button></div><audio aria-label="Preview reference recording" controls src={preview||undefined} onError={()=>setPreviewError(true)}/>{previewError&&<p>Your browser cannot preview this format. You can still convert the file.</p>}</div>}
      </section>
      <section className="card conversion-card">
        <h2><Mic2 size={20}/>Make it your voice</h2>
        <p>The reference controls what is said. Your saved profile supplies the voice.</p>
        <label className="field-label">Output voice<select aria-label="Output voice" value={selected} disabled={busy||active} onChange={e=>onSelect(e.target.value)}><option value="">Choose your voice</option>{profiles.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
        {!profiles.length&&<button className="button secondary" onClick={onVoices}>Create a voice profile</button>}
        <CleanupSelect value={cleanup} onChange={setCleanup}/>
        <div className="conversion-promise"><Check size={18}/><div><strong>Keep the original timing</strong><p>Detected pauses stay in place. Speech segments are fitted to the reference duration.</p></div></div>
        <p className="conversion-note">Works directly from speech, including English and Telugu; no script or translation is needed. Voice similarity and delivery can vary. Use clean narration without music or overlapping speakers and listen before exporting.</p>
        {!!health&&!ready&&<p className="warning">Voice conversion needs the acoustic model installed by setup.bat. Restart or refresh after setup.</p>}
        {error&&<p role="alert" className="warning">{error}</p>}
        <button className="button primary full" disabled={!file||!profile?.active_reference||!ready||active||busy} onClick={convert}>{busy||active?<LoaderCircle size={18} className="spin"/>:<AudioLines size={18}/>} {busy?'Uploading and preparing…':active?(job?.cleaned_from?'Cleaning audio…':'Converting…'):'Convert to my voice'}</button>
        <p className="conversion-local">Processed on this computer. Output is audio (WAV or MP3).</p>
      </section>
    </div>
    <section className="card conversion-card conversion-result">
      <h2><AudioLines size={20}/>Your converted narration{job&&<span className={`job-badge ${job.status}`}>{job.status}</span>}</h2>
      {!job?<p>Upload a reference and choose your voice. Your converted audio will appear here.</p>:<>
        <p><strong>{job.source_name}</strong> · {job.profile_name} · {formatTime(job.source_duration||0)} source</p>
        {active&&<div className="generation-progress" role="status"><p>{status}</p><progress value={job.completed_chunks} max={job.total_chunks}/><div className="progress-bottom"><span>{job.completed_chunks}/{job.total_chunks} segments saved{job.eta_seconds?` · About ${formatTime(job.eta_seconds)} remaining`:''}</span><button className="button secondary" disabled={busy||job.status==='cancelling'} onClick={()=>void run(()=>api<Job>(`/jobs/${job.id}/cancel`,'POST'))}>Cancel conversion</button></div></div>}
        {job.error&&<p className="warning" role="alert">{job.error}</p>}
        {['failed','interrupted','cancelled'].includes(job.status)&&<button className="button secondary" disabled={busy} onClick={()=>void run(()=>api<Job>(`/jobs/${job.id}/resume`,'POST'))}>Resume saved conversion</button>}
        {job.status==='complete'&&job.audio_url&&<><AudioPlayer key={job.id} url={job.audio_url}/><AudioCleanup key={`cleanup-${job.id}`} job={job} onJob={onJob} onUpdated={onUpdated}/><div className="conversion-downloads"><span>{formatTime(job.duration||0)} · 24 kHz · Original timeline preserved</span><a className="button secondary" href={`/api/jobs/${job.id}/audio/mp3?bitrate=192&download=true`} download>Download MP3</a><a className="button primary" href={`/api/jobs/${job.id}/audio/wav?download=true`} download>Download WAV</a></div><details><summary>Compare with the original</summary><audio aria-label="Original recording for comparison" controls src={`/api/jobs/${job.id}/source`}/></details></>}
      </>}
    </section>
  </section>
}
