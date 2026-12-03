import {useState} from 'react'
import {afterEach,beforeEach,describe,expect,it,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import MixedLanguageStudio,{mixedDefaults,type MixedMode} from './MixedLanguageStudio'
import type {Health,Job,Profile} from './api'

vi.mock('./AudioPlayer',()=>({default:()=> <div>Mixed audio player</div>}))
describe.each([['tenglish','te','Tenglish','Telugu','ఈ రోజు మన new project గురించి మాట్లాడుకుందాం. Let’s get started!'],['hinglish','hi','Hinglish','Hindi','आज हम अपने new project के बारे में बात करेंगे। Let’s get started!']] as const)('%s narration',(mode,language,title,native,mixed)=>{
const fetchMock=vi.fn(),onRefresh=vi.fn(async()=>{}),onUpdated=vi.fn()
const profile={id:'voice',name:'My voice',active_reference:'ref'} as Profile
const health={status:'ok',models:{en:{downloaded:true},te:{downloaded:true},hi:{downloaded:true}}} as Health
const completed={id:'take',kind:mode,script:mixed,profile_id:'voice',profile_name:'My voice',settings:mixedDefaults(language),status:'complete',chunks:[],completed_chunks:1,total_chunks:1,duration:5,audio_url:'/api/jobs/take/audio/wav'} as unknown as Job
function Studio({initial=null,currentHealth=health,restore=null}:{initial?:Job|null;currentHealth?:Health;restore?:Job|null}){
  const [job,setJob]=useState(initial)
  return <MixedLanguageStudio mode={mode as MixedMode} profiles={[profile]} selected="voice" onSelect={()=>{}} health={currentHealth} job={job} onJob={setJob} restoreJob={restore} onUpdated={onUpdated} onVoices={()=>{}} onRefresh={onRefresh}/>
}
beforeEach(()=>{localStorage.clear();vi.stubGlobal('fetch',fetchMock)})
afterEach(()=>{cleanup();vi.clearAllMocks();vi.unstubAllGlobals()})

it('submits mixed text intact to the selected mixed-language workflow with actual delivery settings',async()=>{
  fetchMock.mockResolvedValue({ok:true,json:async()=>completed})
  render(<Studio/>)
  expect(screen.getByRole('button',{name:`Generate ${title} audio`})).toBeDisabled()
  fireEvent.change(screen.getByRole('textbox',{name:`${native} + English script`}),{target:{value:mixed}})
  fireEvent.change(screen.getByRole('combobox',{name:`${title} delivery`}),{target:{value:'Calm'}})
  fireEvent.click(screen.getByRole('button',{name:`Generate ${title} audio`}))
  await waitFor(()=>expect(fetchMock).toHaveBeenCalled())
  expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toMatchObject({mode,profile_id:'voice',script:mixed,settings:{language,speed:.95,expressiveness:.35,sentence_pause:.3,paragraph_pause:.7}})
  expect(await screen.findByText('Mixed audio player')).toBeInTheDocument()
  expect(screen.getByRole('link',{name:'Download WAV'})).toHaveAttribute('href','/api/jobs/take/audio/wav?download=true')
})

it('keeps its draft and settings separate from Voice Studio and restores them on reopening',async()=>{
  localStorage.setItem('voice-studio-script','Keep my English draft.')
  localStorage.setItem('voice-studio-language','en')
  const otherKey=`voice-studio-${mode==='hinglish'?'tenglish':'hinglish'}-draft`
  localStorage.setItem(otherKey,'Keep the other mixed draft.')
  const view=render(<Studio/>)
  fireEvent.change(screen.getByRole('textbox',{name:`${native} + English script`}),{target:{value:mixed}})
  fireEvent.change(screen.getByRole('slider',{name:`${title} expression`}),{target:{value:'0.4'}})
  await waitFor(()=>expect(localStorage.getItem(`voice-studio-${mode}-draft`)).toBe(mixed))
  expect(localStorage.getItem('voice-studio-script')).toBe('Keep my English draft.')
  expect(localStorage.getItem('voice-studio-language')).toBe('en')
  expect(localStorage.getItem(otherKey)).toBe('Keep the other mixed draft.')
  view.unmount();render(<Studio/>)
  expect(screen.getByRole('textbox',{name:`${native} + English script`})).toHaveValue(mixed)
  expect(screen.getByRole('slider',{name:`${title} expression`})).toHaveValue('0.4')
})

it('explains missing multilingual setup even if English is installed and allows checking again',async()=>{
  render(<Studio currentHealth={{...health,models:{...health.models!,[language]:{model:'multilingual',downloaded:false,state:'unloaded',error:null}}}}/>)
  fireEvent.change(screen.getByRole('textbox',{name:`${native} + English script`}),{target:{value:mixed}})
  expect(screen.getByRole('button',{name:`Generate ${title} audio`})).toBeDisabled()
  expect(screen.getByText(new RegExp(`Install the ${native}`))).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button',{name:'Check again'}))
  expect(onRefresh).toHaveBeenCalled()
})

it('makes a different take with the current draft and a new seed',async()=>{
  fetchMock.mockResolvedValue({ok:true,json:async()=>({...completed,id:'another'})})
  render(<Studio initial={completed} restore={completed}/>)
  fireEvent.click(screen.getByRole('button',{name:'Try another take'}))
  await waitFor(()=>expect(fetchMock).toHaveBeenCalled())
  expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toMatchObject({script:mixed,settings:{seed:43,language}})
})

it('polls a resumed saved narration and exposes the completed player',async()=>{
  fetchMock.mockImplementation(async(url:string)=>({ok:true,json:async()=>url.endsWith('/resume')?{...completed,status:'queued'}:completed}))
  render(<Studio initial={{...completed,status:'interrupted'}}/>)
  fireEvent.click(screen.getByRole('button',{name:'Resume saved narration'}))
  expect(await screen.findByText('Mixed audio player',{}, {timeout:3000})).toBeInTheDocument()
  expect(fetchMock).toHaveBeenCalledWith('/api/jobs/take/resume',expect.objectContaining({method:'POST'}))
  expect(onUpdated).toHaveBeenCalled()
})

it('shows API failures beside Generate and permits retrying',async()=>{
  fetchMock.mockResolvedValue({ok:false,json:async()=>({detail:'Reference audio is unavailable.'})})
  render(<Studio restore={completed}/>)
  fireEvent.click(screen.getByRole('button',{name:`Generate ${title} audio`}))
  expect(await screen.findByRole('alert')).toHaveTextContent('Reference audio is unavailable.')
  expect(screen.getByRole('button',{name:`Generate ${title} audio`})).toBeEnabled()
})

})
