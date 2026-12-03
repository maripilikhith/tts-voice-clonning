import {afterEach,beforeEach,describe,expect,it,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import App from './App'
vi.mock('./AudioPlayer',()=>({default:()=> <div>Audio waveform</div>}))
const fetchMock=vi.fn()
beforeEach(()=>{localStorage.clear();vi.stubGlobal('fetch',fetchMock);fetchMock.mockImplementation(async(url:string)=>({ok:true,json:async()=>url.endsWith('/health')?{status:'ok',model_downloaded:true,model_state:'unloaded',gpu:null}:[]}))})
afterEach(()=>{cleanup();vi.restoreAllMocks();vi.clearAllMocks();vi.unstubAllGlobals();delete document.documentElement.dataset.theme;document.documentElement.style.removeProperty('color-scheme')})
describe('appearance control',()=>{
  it('switches both ways repeatedly and restores the saved theme after a reload',async()=>{
    let view=render(<App/>);await screen.findByText('Running locally')
    for(let i=0;i<2;i++){
      fireEvent.click(screen.getByRole('button',{name:'Switch to dark mode'}))
      expect(document.documentElement).toHaveAttribute('data-theme','dark')
      expect(document.documentElement.style.colorScheme).toBe('dark')
      expect(localStorage.getItem('voice-studio-theme')).toBe('dark')
      fireEvent.click(screen.getByRole('button',{name:'Switch to light mode'}))
      expect(document.documentElement).toHaveAttribute('data-theme','light')
      expect(document.documentElement.style.colorScheme).toBe('only light')
      expect(localStorage.getItem('voice-studio-theme')).toBe('light')
    }
    fireEvent.click(screen.getByRole('button',{name:'Switch to dark mode'}))
    view.unmount()
    view=render(<App/>);await screen.findByText('Running locally')
    expect(document.documentElement).toHaveAttribute('data-theme','dark')
    fireEvent.click(screen.getByRole('button',{name:'Switch to light mode'}))
    view.unmount()
    render(<App/>);await screen.findByText('Running locally')
    expect(document.documentElement).toHaveAttribute('data-theme','light')
    expect(screen.getByRole('button',{name:'Switch to dark mode'})).toBeEnabled()
  })
  it('can change appearance when browser storage is blocked',async()=>{
    vi.spyOn(Storage.prototype,'getItem').mockImplementation(()=>{throw new Error('Storage blocked')})
    vi.spyOn(Storage.prototype,'setItem').mockImplementation(()=>{throw new Error('Storage blocked')})
    render(<App/>);await screen.findByText('Running locally')
    fireEvent.click(screen.getByRole('button',{name:'Switch to dark mode'}))
    expect(document.documentElement).toHaveAttribute('data-theme','dark')
    fireEvent.click(screen.getByRole('button',{name:'Switch to light mode'}))
    expect(document.documentElement).toHaveAttribute('data-theme','light')
  })
})
describe('critical studio workflow',()=>{
  it('restores the chosen voice after profiles finish loading',async()=>{
    localStorage.setItem('voice-studio-profile','second')
    fetchMock.mockImplementation(async(url:string)=>({ok:true,json:async()=>url.endsWith('/health')?{status:'ok',model_downloaded:true,model_state:'unloaded',gpu:null}:url.endsWith('/profiles')?[{id:'first',name:'First voice',references:[],active_reference:'a'},{id:'second',name:'Second voice',references:[],active_reference:'b'}]:[]}))
    render(<App/>);await screen.findByText('Running locally')
    expect(screen.getByRole('combobox',{name:'Voice profile'})).toHaveValue('second')
  })
  it('requires a saved reference before generation and persists a script draft',async()=>{
    render(<App/>);await screen.findByText('Running locally')
    expect(screen.getByRole('button',{name:'Generate voice'})).toBeDisabled()
    fireEvent.change(screen.getByRole('textbox',{name:'Narration script'}),{target:{value:'A story in my own voice.'}})
    await waitFor(()=>expect(localStorage.getItem('voice-studio-script')).toBe('A story in my own voice.'))
    expect(screen.getByText(/6 words/)).toBeInTheDocument()
  })
  it('supports clear, undo, redo and navigation without losing the draft',async()=>{
    render(<App/>);await screen.findByText('Running locally')
    const editor=screen.getByRole('textbox',{name:'Narration script'})
    fireEvent.change(editor,{target:{value:'Keep this draft.'}})
    fireEvent.click(screen.getByRole('button',{name:'Clear script'}));expect(editor).toHaveValue('')
    fireEvent.click(screen.getByRole('button',{name:'Undo'}));expect(editor).toHaveValue('Keep this draft.')
    fireEvent.click(screen.getByRole('button',{name:'Redo'}));expect(editor).toHaveValue('')
    fireEvent.click(screen.getByRole('button',{name:'Undo'}))
    fireEvent.click(screen.getByRole('button',{name:'My Voices'}));expect(screen.getByText('Add a voice')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button',{name:'Voice Studio'}));expect(screen.getByRole('textbox',{name:'Narration script'})).toHaveValue('Keep this draft.')
  })
  it('surfaces server errors without pretending generation succeeded',async()=>{
    fetchMock.mockRejectedValue(new Error('Offline'))
    render(<App/>);expect(await screen.findByRole('alert')).toHaveTextContent('local server is unavailable')
    expect(screen.getByRole('button',{name:'Generate voice'})).toBeDisabled()
  })
})

it('sends Telugu text and the selected language while preserving English controls',async()=>{
  let submitted:any
  const health={status:'ok',model_downloaded:true,model_state:'unloaded',gpu:null,models:{en:{downloaded:true,state:'unloaded'},te:{downloaded:true,state:'unloaded'}}}
  fetchMock.mockImplementation(async(url:string,options:any)=>({ok:true,json:async()=>{
    if(url.endsWith('/health'))return health
    if(url.endsWith('/profiles'))return [{id:'voice',name:'My voice',references:[],active_reference:'ref'}]
    if(url.endsWith('/jobs')&&options?.method==='POST'){
      submitted=JSON.parse(options.body)
      return {id:'job',...submitted,profile_name:'My voice',created_at:new Date().toISOString(),status:'queued',chunks:[],completed_chunks:0,total_chunks:1}
    }
    return []
  }}))
  render(<App/>);await screen.findByText('Running locally')
  const language=screen.getByRole('combobox',{name:'Language'})
  expect(language).toHaveValue('en')
  fireEvent.change(language,{target:{value:'te'}})
  const text='నమస్కారం! ఇది తెలుగు పరీక్ష.'
  fireEvent.change(screen.getByRole('textbox',{name:'Narration script'}),{target:{value:text}})
  expect(screen.getByRole('textbox',{name:'Narration script'})).toHaveAttribute('lang','te')
  expect(screen.getByRole('slider',{name:/Speaking speed/})).toHaveValue('1')
  expect(screen.getByRole('slider',{name:/Expressiveness/})).toHaveValue('0.5')
  fireEvent.click(screen.getByRole('button',{name:'Generate voice'}))
  await waitFor(()=>expect(submitted?.settings.language).toBe('te'))
  expect(submitted.script).toBe(text)
  expect(localStorage.getItem('voice-studio-language')).toBe('te')
})

it('keeps English usable when Telugu has not been installed',async()=>{
  fetchMock.mockImplementation(async(url:string)=>({ok:true,json:async()=>url.endsWith('/health')?{status:'ok',model_downloaded:true,model_state:'unloaded',gpu:null,models:{en:{downloaded:true},te:{downloaded:false}}}:url.endsWith('/profiles')?[{id:'voice',name:'My voice',references:[],active_reference:'ref'}]:[]}))
  render(<App/>);await screen.findByText('Running locally')
  fireEvent.change(screen.getByRole('textbox',{name:'Narration script'}),{target:{value:'Ready to speak.'}})
  const generate=screen.getByRole('button',{name:'Generate voice'})
  expect(generate).toBeEnabled()
  fireEvent.change(screen.getByRole('combobox',{name:'Language'}),{target:{value:'te'}})
  expect(generate).toBeDisabled()
  expect(screen.getByText(/model needs setup/)).toHaveTextContent('setup-telugu.bat')
  fireEvent.change(screen.getByRole('combobox',{name:'Language'}),{target:{value:'en'}})
  expect(generate).toBeEnabled()
})

it('selects Telugu for pasted Telugu text and explains a conflicting English selection',async()=>{
  fetchMock.mockImplementation(async(url:string)=>({ok:true,json:async()=>url.endsWith('/health')?{status:'ok',model_downloaded:true,models:{en:{downloaded:true},te:{downloaded:true}}}:url.endsWith('/profiles')?[{id:'voice',name:'My voice',references:[],active_reference:'ref'}]:[]}))
  render(<App/>);await screen.findByText('Running locally')
  fireEvent.change(screen.getByRole('textbox',{name:'Narration script'}),{target:{value:'నమస్కారం! తెలుగు పరీక్ష.'}})
  expect(screen.getByRole('combobox',{name:'Language'})).toHaveValue('te')
  expect(screen.getByRole('button',{name:'Generate voice'})).toBeEnabled()
  fireEvent.change(screen.getByRole('combobox',{name:'Language'}),{target:{value:'en'}})
  expect(screen.getByRole('button',{name:'Generate voice'})).toBeDisabled()
  expect(screen.getByRole('alert')).toHaveTextContent('This script contains Telugu')
  fireEvent.click(screen.getByRole('button',{name:'Use Telugu'}))
  expect(screen.getByRole('button',{name:'Generate voice'})).toBeEnabled()
})

it('opens saved conversions in their separate sidebar section',async()=>{
  fetchMock.mockImplementation(async(url:string)=>({ok:true,json:async()=>url.endsWith('/health')?{status:'ok',model_downloaded:true}:url.endsWith('/jobs')?[{id:'vc',kind:'conversion',source_name:'Guide narration.mp3',source_duration:12,profile_name:'My voice',script:'',settings:{language:'en'},status:'complete',duration:12,created_at:new Date().toISOString(),chunks:[],audio_url:'/api/jobs/vc/audio/wav'}]:[]}))
  render(<App/>);await screen.findByText('Running locally')
  fireEvent.click(screen.getByRole('button',{name:'Generation History'}))
  fireEvent.click(await screen.findByRole('button',{name:'Open'}))
  expect(screen.getByRole('heading',{name:'Same delivery. Your voice.'})).toBeVisible()
  expect(screen.getByRole('link',{name:'Download WAV'})).toHaveAttribute('href','/api/jobs/vc/audio/wav?download=true')
})

it('restores a Telugu draft with the Telugu model even when the old preference was English',async()=>{
  localStorage.setItem('voice-studio-script','నమస్కారం. ఇది నా తెలుగు కథ.')
  localStorage.setItem('voice-studio-language','en')
  render(<App/>);await screen.findByText('Running locally')
  expect(screen.getByRole('combobox',{name:'Language'})).toHaveValue('te')
  expect(screen.getByRole('textbox',{name:'Narration script'})).toHaveValue('నమస్కారం. ఇది నా తెలుగు కథ.')
})

it('keeps Tenglish history and text in its separate sidebar section',async()=>{
  const script='మన new project ready గా ఉంది.'
  localStorage.setItem('voice-studio-script','Keep the original studio draft.')
  fetchMock.mockImplementation(async(url:string)=>({ok:true,json:async()=>url.endsWith('/health')?{status:'ok',model_downloaded:true,models:{te:{downloaded:true}}}:url.endsWith('/jobs')?[{id:'mixed',kind:'tenglish',script,profile_id:'voice',profile_name:'My voice',settings:{language:'te',speed:1,expressiveness:.5,cfg_weight:.5,sentence_pause:.2,paragraph_pause:.55,seed:42,normalize:true},status:'complete',duration:5,created_at:new Date().toISOString(),chunks:[],audio_url:'/api/jobs/mixed/audio/wav'}]:[]}))
  render(<App/>);await screen.findByText('Running locally')
  fireEvent.click(screen.getByRole('button',{name:'Generation History'}))
  fireEvent.click(await screen.findByRole('button',{name:'Open'}))
  expect(screen.getByRole('heading',{name:'Tenglish. In your voice.'})).toBeVisible()
  expect(screen.getByRole('textbox',{name:'Telugu + English script'})).toHaveValue(script)
  fireEvent.click(screen.getByRole('button',{name:'Voice Studio'}))
  expect(screen.getByRole('textbox',{name:'Narration script'})).toHaveValue('Keep the original studio draft.')
})

it('keeps Hinglish history and text in its separate sidebar section',async()=>{
  const script='हमारा new project ready है।'
  localStorage.setItem('voice-studio-script','Keep the original studio draft.')
  fetchMock.mockImplementation(async(url:string)=>({ok:true,json:async()=>url.endsWith('/health')?{status:'ok',model_downloaded:true,models:{hi:{downloaded:true}}}:url.endsWith('/jobs')?[{id:'mixed',kind:'hinglish',script,profile_id:'voice',profile_name:'My voice',settings:{language:'hi',speed:1,expressiveness:.5,cfg_weight:.5,sentence_pause:.2,paragraph_pause:.55,seed:42,normalize:true},status:'complete',duration:5,created_at:new Date().toISOString(),chunks:[],audio_url:'/api/jobs/mixed/audio/wav'}]:[]}))
  render(<App/>);await screen.findByText('Running locally')
  fireEvent.click(screen.getByRole('button',{name:'Generation History'}))
  fireEvent.click(await screen.findByRole('button',{name:'Open'}))
  expect(screen.getByRole('heading',{name:'Hinglish. In your voice.'})).toBeVisible()
  expect(screen.getByRole('textbox',{name:'Hindi + English script'})).toHaveValue(script)
  fireEvent.click(screen.getByRole('button',{name:'Voice Studio'}))
  expect(screen.getByRole('textbox',{name:'Narration script'})).toHaveValue('Keep the original studio draft.')
})
