import { ArrowRight } from "lucide-react";
import { Stage } from "@/presentation/Stage";

export function Hero() {
  return <Stage workflow="#process" primary={
    <a className="dl-button" href="/presentation#projects">Explore demo <ArrowRight size={19}/></a>
  }/>;
}
