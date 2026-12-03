import MixedLanguageStudio,{mixedDefaults,type MixedStudioProps} from './MixedLanguageStudio'

export const tenglishDefaults=mixedDefaults('te')
export default function TenglishStudio(props:MixedStudioProps){return <MixedLanguageStudio mode="tenglish" {...props}/>}
