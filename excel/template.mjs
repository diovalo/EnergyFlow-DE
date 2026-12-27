import { Workbook, SpreadsheetFile } from "@oai/artifact-tool";

const book = Workbook.create();
const annual = ["Year","Output\nTWh","Grid load\nTWh","Renewable\nshare","Mean price\n€/MWh","Price SD\n€/MWh","Negative\nhours","Hours"];
const monthly = ["Month", ...annual.slice(1,5), "Negative\nhours","Minimum\n€/MWh","Maximum\n€/MWh","Price SD\n€/MWh"];
const mix = ["Technology","Output\nTWh","Output\nshare","Capture\n€/MWh","Market\n€/MWh","Capture\nrate","Spread\n€/MWh"];
function header(s,row,labels) {
  const band = s.getRangeByIndexes(row-1,1,1,labels.length);
  band.values = [labels];
  band.format.fill = "#15364B";
  band.format.font = {name:"Calibri",size:10,bold:true,color:"#FFFFFF"};
  band.format.horizontalAlignment = "center";
  band.format.wrapText = true;
  band.format.rowHeight = 32;
}
function page(name,title,labels) {
  const s = book.worksheets.add(name);
  s.showGridLines = false;
  const area = s.getRange("B2:K77");
  area.format.font = {name:"Calibri",size:11,color:"#15364B"};
  area.format.columnWidth = 15;
  area.format.rowHeight = 18;
  s.getRange("A1").format.columnWidth = 2;
  s.getRange("B2").values = [[title]];
  s.getRange("B2").format.font = {name:"Calibri",size:18,bold:true,color:"#15364B"};
  s.getRange("B2").format.rowHeight = 30;
  s.getRange("B3").values = [["ENERGYFLOW DE     /     "+name.toUpperCase()+"     /     GERMANY   •   DE-LU DAY-AHEAD PRICES"]];
  s.getRange("B3").format.font = {name:"Calibri",size:10,bold:true,color:"#007E78"};
  if(labels) header(s,5,labels);
  return s;
}
const main = page("Executive","German electricity market",annual);
main.getRange("B6").values = [[2025]];
main.getRange("B6").format.fill = "#FFE4AF";
main.getRange("C6:I6").format.fill = "#DDF3EF";
main.getRange("B6:I6").format.font = {name:"Calibri",size:14,bold:true,color:"#15364B"};
main.getRange("B6:I6").format.rowHeight = 30;
main.getRange("B8").values = [["Annual comparison     /     Choose a year in the gold cell above."]];
header(main,9,annual);
const green = page("Generation","Generation mix",mix);
green.getRange("B5").format.columnWidth = 30;
const demand = ["Month","Mean load\nGW","Maximum\nGW","Residual\nGW","Peak load\nGW","Off-peak\nGW","Peak price\n€/MWh","Off-peak\n€/MWh"];
const weather = ["Month","Air temp.\n°C","Wind speed\nm/s","Radiation\nW/m²","Wind\nTWh","Solar\nTWh","Load\nTWh","Price\n€/MWh"];
const trade = ["Partner","Exports\nTWh","Imports\nTWh","Net exports\nTWh","Reported\nintervals","Expected\nintervals","Coverage","Code"];
page("Demand","Demand and seasonality",demand);
const prices = page("Prices","Day-ahead prices and volatility",[monthly[0],monthly[4],...monthly.slice(6),monthly[5],"Negative\nshare","Hours"]);
page("Renewables","Renewable value",["Technology","Output\nTWh","Output\nshare","Capture\n€/MWh","Market\n€/MWh","Capture\nrate","Spread\n€/MWh","Spot value\n€ million"]);
page("Weather","Weather and energy",weather);
page("Trade","Cross-border electricity trade",trade);
const crisis=page("Crisis","Energy crisis and nuclear exit",["Month","2021\n€/MWh","2022\n€/MWh","2023\n€/MWh","2022 change\n€/MWh","2022 change\n%","2022 SD\n€/MWh","Price rank"]);
header(crisis,26,["Period","From","Through","Hours","Nuclear\nTWh","Output\nTWh","Renewable\nshare","Mean price\n€/MWh"]);
const history=["Run","Status","Complete","Consistent","Warnings","Failures"];
const quality=page("Quality","Data quality",["Category","Checks","Passed","Warnings","Failures"]);
header(quality,16,history);
const perf = page("Monthly","Monthly market performance",[...monthly.slice(0,5),"Load less\noutput TWh",monthly[5],"Hours"]);
page("Pivots","Market exploration");
page("AnnualData","Annual observations",annual);
page("MonthlyData","Monthly observations",["Year",...monthly,"Hours"]);
page("MixData","Generation by technology",["Year",...mix]);
for(const [name,labels,count] of [["Demand",demand,12],["Weather",weather,12],["Trade",trade,11]]){
  page(name+"Data",name+" observations",["Year",...labels]);
  const s=book.worksheets.getItem(name);
  s.getRange("I2").formulas=[["=Executive!B6"]];
  for(let i=0;i<count;i++){
    s.getRangeByIndexes(5+i,1,1,8).formulas=[[..."CDEFGHIJ"].map(c=>{
      const f="INDEX("+name+"Data!"+c+"6:"+c+(5+6*count)+",(MATCH(I2,Executive!B10:B15,0)-1)*"+count+"+"+(i+1)+")";
      return name==="Trade" && c==="F" ? '=IF(F'+(i+6)+'=G'+(i+6)+','+f+',"")' : "="+f;
    })];
  }
}
page("Checks","Latest monitoring rules",["Rule","Category","Status","Issues"]);
page("History","Completed monitoring runs",history);
const value=book.worksheets.getItem("Renewables");
value.getRange("I2").formulas=[["=Executive!B6"]];
for(let r=6;r<=11;r++) value.getRange("B"+r+":I"+r).formulas=[Array.from("BCDEFGH",c=>"=Generation!"+c+r).concat("=C"+r+"*E"+r)];
for(const sheet of [perf,green,prices]) sheet.getRange("I2").formulas = [["=Executive!B6"]];
const letters = "BCDEFGHI";
for(let i=0;i<6;i++) main.getRange("B"+(10+i)+":I"+(10+i)).formulas = [[...letters].map(c=>"=AnnualData!"+c+(6+i))];
main.getRange("C6:I6").formulas = [[...letters.slice(1)].map(c=>"=INDEX("+c+"10:"+c+"15,MATCH(B6,B10:B15,0))")];
for(const [s,source,cols] of [[perf,"MonthlyData","CDEFG-HL"],[green,"MixData","CDEFGHI"],[prices,"MonthlyData","CGIJKH-L"]]){
  for(let i=0;i<12;i++){
    const row=i+6;
    s.getRangeByIndexes(row-1,1,1,cols.length).formulas = [[...cols].map(c=>{
      if(c==="-") return s===perf ? "=D"+row+"-C"+row : "=G"+row+"/I"+row;
      const f="INDEX("+source+"!"+c+"6:"+c+"77,(MATCH(I2,Executive!B10:B15,0)-1)*12+"+(i+1)+")";
      return s===green && "FHI".includes(c) ? '=IF(C'+row+'=0,"n.a.",'+f+')' : "="+f;
    })];
  }
}
book.recalculate();
console.log((await book.inspect({kind:"table",range:"Executive!B5:I6",include:"values,formulas",tableMaxRows:2,tableMaxCols:8})).ndjson);
await (await SpreadsheetFile.exportXlsx(book)).save("excel/template.xlsx");
