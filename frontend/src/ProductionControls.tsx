import {useEffect,useRef} from 'react'
import {Plus,Trash2} from 'lucide-react'
import type {Health,Settings} from './api'

export function pronunciationError(settings:Settings){
  return (settings.pronunciations||[]).some(r=>!r.written.trim()||!r.spoken.trim())?'Finish both fields in each pronunciation rule, or remove the empty rule.':''
}

export default function ProductionControls({settings,health,onChange,disabled=false,referenceId,prefix='Studio'}:{settings:Settings;health:Health|null;onChange:(updates:Partial<Settings>)=>void;disabled?:boolean;referenceId?:string;prefix?:string}){
  const previous=useRef(referenceId)
  useEffect(()=>{if(previous.current!==referenceId){previous.current=referenceId;if(settings.reference_text_reference!==referenceId)onChange({reference_text:''})}},[referenceId])
  const rules=settings.pronunciations||[]
  return <fieldset className="production-controls" disabled={disabled}>
    <label className="field-label">Voice engine<select aria-label={`${prefix} voice engine`} value={settings.engine||'classic'} onChange={e=>onChange({engine:e.target.value as 'classic'|'volt'})}>
      <option value="classic">Classic · Chatterbox</option><option value="volt" disabled={!health?.engines?.volt?.downloaded}>Volt · multilingual {health?.engines?.volt?.downloaded?'':'(setup required)'}</option>
    </select></label>
    <p className="hint">{settings.engine==='volt'?'Preview release for Telugu, Hindi and English voice cloning. Audition phrasing and voice match before a full render.':'The original voice engine, with expression and voice guidance controls.'}</p>
    {health&&!health.engines?.volt?.downloaded&&<p className="hint">To add Volt, run setup-volt.bat once, then refresh this page. It needs a CUDA GPU with about 8 GB of memory.</p>}
    {settings.engine==='volt'&&<details className="production-details"><summary>Reference transcript & delivery variation</summary>
      <label className="field-label">Exact words in your voice recording<textarea aria-label={`${prefix} reference transcript`} rows={3} maxLength={2000} value={settings.reference_text||''} onChange={e=>onChange({reference_text:e.target.value,reference_text_reference:referenceId})} placeholder="Optional: type exactly what you said in the saved, trimmed voice recording."/></label>
      <p className="hint">An accurate transcript lets the model use the reference speech as well as your speaker embedding. Leave blank if unsure. This is the recording’s transcript, not your new script.</p>
      <label className="field-label">Delivery variation · {(settings.temperature??.8).toFixed(2)}<input aria-label={`${prefix} delivery variation`} type="range" min=".3" max="1.2" step=".05" value={settings.temperature??.8} onChange={e=>onChange({temperature:+e.target.value})}/></label>
      <p className="hint">Lower values are more consistent; higher values introduce more variation. Start at 0.80.</p>
    </details>}
    <details className="production-details"><summary>Pronunciation dictionary {rules.length>0&&`· ${rules.length} rules`}</summary>
      <p className="hint">Write how names or abbreviations should sound. Rules match whole words and are case-sensitive. Your original script is preserved; subtitles follow the spoken text.</p>
      {rules.map((rule,i)=><div className="pronunciation-row" key={i}>
        <label className="field-label">Written<input aria-label={`${prefix} written word ${i+1}`} maxLength={80} value={rule.written} onChange={e=>onChange({pronunciations:rules.map((r,n)=>n===i?{...r,written:e.target.value}:r)})} placeholder="AI"/></label>
        <label className="field-label">Speak as<input aria-label={`${prefix} spoken word ${i+1}`} maxLength={160} value={rule.spoken} onChange={e=>onChange({pronunciations:rules.map((r,n)=>n===i?{...r,spoken:e.target.value}:r)})} placeholder="A I"/></label>
        <button type="button" className="icon-button" aria-label={`${prefix} remove pronunciation ${i+1}`} onClick={()=>onChange({pronunciations:rules.filter((_,n)=>n!==i)})}><Trash2 size={16}/></button>
      </div>)}
      <button type="button" className="text-button" disabled={rules.length>=50} onClick={()=>onChange({pronunciations:[...rules,{written:'',spoken:''}]})}><Plus size={15}/>Add pronunciation</button>
      {pronunciationError(settings)&&<p className="hint">{pronunciationError(settings)}</p>}
    </details>
  </fieldset>
}
