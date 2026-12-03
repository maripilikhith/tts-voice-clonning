import MixedLanguageStudio,{mixedDefaults,type MixedStudioProps} from './MixedLanguageStudio'

export const hinglishDefaults=mixedDefaults('hi')
export default function HinglishStudio(props:MixedStudioProps){return <MixedLanguageStudio mode="hinglish" {...props}/>}
