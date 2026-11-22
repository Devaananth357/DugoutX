import order from "../../data/ai/auction-order.json";
import { SHEET_PLAYERS } from "@/lib/ai";
import type { AiPlayer } from "@/lib/ai";

const playersById=new Map(SHEET_PLAYERS.map(player=>[player.id,player]));

export type AuctionLot=AiPlayer&{setName:string;basePrice:number};

export function getAuctionBasePrice(player:AiPlayer){
  const quality=Math.max(player.batting,player.bowling);
  // The sheet's baseSalary records an existing contract/trade amount, not an auction opening price.
  return quality>=85?2:quality>=75?1.5:.5;
}

export function getAuctionPool(retainedIds:Set<number>):AuctionLot[]{
  return order.sets.flatMap(set=>set.playerIds.map(id=>{
    const player=playersById.get(id);if(!player||retainedIds.has(id))return null;
    const basePrice=getAuctionBasePrice(player);
    return{...player,setName:set.name,basePrice};
  }).filter((player):player is AuctionLot=>player!==null));
}

export function getAuctionPlayer(id:number){return playersById.get(id)??null;}
