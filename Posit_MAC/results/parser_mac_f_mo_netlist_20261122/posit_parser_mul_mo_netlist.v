// Copyright 1986-2022 Xilinx, Inc. All Rights Reserved.
// Copyright 2022-2026 Advanced Micro Devices, Inc. All Rights Reserved.
// --------------------------------------------------------------------------------
// Tool Version: Vivado v.2026.1 (win64) Build 6511674 Tue Jun 16 11:02:23 MDT 2026
// Date        : Sun Nov 22 22:06:01 2026
// Host        : MSI running 64-bit major release  (build 9200)
// Command     : write_verilog -force -mode funcsim {C:/HCMUT/HK261/Do an
//               2/Posit_MAC/results/parser_mac_f_mo_netlist_20261122/posit_parser_mul_mo_netlist.v}
// Design      : posit_parser_mul_mo
// Purpose     : This verilog netlist is a functional simulation representation of the design and should not be modified
//               or synthesized. This netlist cannot be used for SDF annotated simulation.
// Device      : xc7a35tcpg236-1
// --------------------------------------------------------------------------------
`timescale 1 ps / 1 ps

module dyn_left_shifter
   (in,
    b,
    out);
  input [28:0]in;
  input [4:0]b;
  output [28:0]out;

  wire [4:0]b;
  wire [28:0]in;
  wire [28:0]out;
  wire \out[1]_INST_0_i_1_n_0 ;
  wire [26:23]stage1;
  wire [28:0]stage2;
  wire [26:1]stage3;
  wire [28:8]stage4;

  LUT6 #(
    .INIT(64'h0000000000000010)) 
    \out[0]_INST_0 
       (.I0(b[1]),
        .I1(b[0]),
        .I2(in[0]),
        .I3(b[3]),
        .I4(b[2]),
        .I5(b[4]),
        .O(out[0]));
  LUT2 #(
    .INIT(4'h2)) 
    \out[10]_INST_0 
       (.I0(stage4[10]),
        .I1(b[4]),
        .O(out[10]));
  (* SOFT_HLUTNM = "soft_lutpair24" *) 
  LUT2 #(
    .INIT(4'h2)) 
    \out[11]_INST_0 
       (.I0(stage4[11]),
        .I1(b[4]),
        .O(out[11]));
  (* SOFT_HLUTNM = "soft_lutpair20" *) 
  LUT2 #(
    .INIT(4'h2)) 
    \out[12]_INST_0 
       (.I0(stage4[12]),
        .I1(b[4]),
        .O(out[12]));
  LUT6 #(
    .INIT(64'h0000FF000000B8B8)) 
    \out[13]_INST_0 
       (.I0(stage2[9]),
        .I1(b[2]),
        .I2(stage2[13]),
        .I3(stage3[5]),
        .I4(b[4]),
        .I5(b[3]),
        .O(out[13]));
  LUT6 #(
    .INIT(64'hAFA0CFCFAFA0C0C0)) 
    \out[13]_INST_0_i_1 
       (.I0(in[6]),
        .I1(in[7]),
        .I2(b[1]),
        .I3(in[8]),
        .I4(b[0]),
        .I5(in[9]),
        .O(stage2[9]));
  LUT6 #(
    .INIT(64'hAFA0CFCFAFA0C0C0)) 
    \out[13]_INST_0_i_2 
       (.I0(in[10]),
        .I1(in[11]),
        .I2(b[1]),
        .I3(in[12]),
        .I4(b[0]),
        .I5(in[13]),
        .O(stage2[13]));
  LUT6 #(
    .INIT(64'h0000FF000000B8B8)) 
    \out[14]_INST_0 
       (.I0(stage2[10]),
        .I1(b[2]),
        .I2(stage2[14]),
        .I3(stage3[6]),
        .I4(b[4]),
        .I5(b[3]),
        .O(out[14]));
  LUT6 #(
    .INIT(64'hAFA0CFCFAFA0C0C0)) 
    \out[14]_INST_0_i_1 
       (.I0(in[7]),
        .I1(in[8]),
        .I2(b[1]),
        .I3(in[9]),
        .I4(b[0]),
        .I5(in[10]),
        .O(stage2[10]));
  LUT6 #(
    .INIT(64'hAFA0CFCFAFA0C0C0)) 
    \out[14]_INST_0_i_2 
       (.I0(in[11]),
        .I1(in[12]),
        .I2(b[1]),
        .I3(in[13]),
        .I4(b[0]),
        .I5(in[14]),
        .O(stage2[14]));
  LUT6 #(
    .INIT(64'h0000FF000000B8B8)) 
    \out[15]_INST_0 
       (.I0(stage2[11]),
        .I1(b[2]),
        .I2(stage2[15]),
        .I3(stage3[7]),
        .I4(b[4]),
        .I5(b[3]),
        .O(out[15]));
  LUT6 #(
    .INIT(64'hAFA0CFCFAFA0C0C0)) 
    \out[15]_INST_0_i_1 
       (.I0(in[8]),
        .I1(in[9]),
        .I2(b[1]),
        .I3(in[10]),
        .I4(b[0]),
        .I5(in[11]),
        .O(stage2[11]));
  LUT6 #(
    .INIT(64'hAFA0CFCFAFA0C0C0)) 
    \out[15]_INST_0_i_2 
       (.I0(in[12]),
        .I1(in[13]),
        .I2(b[1]),
        .I3(in[14]),
        .I4(b[0]),
        .I5(in[15]),
        .O(stage2[15]));
  LUT6 #(
    .INIT(64'h0C0C0AFA0C0C0A0A)) 
    \out[16]_INST_0 
       (.I0(stage3[16]),
        .I1(stage3[8]),
        .I2(b[4]),
        .I3(b[2]),
        .I4(b[3]),
        .I5(stage2[0]),
        .O(out[16]));
  (* SOFT_HLUTNM = "soft_lutpair21" *) 
  LUT3 #(
    .INIT(8'hB8)) 
    \out[16]_INST_0_i_1 
       (.I0(stage2[12]),
        .I1(b[2]),
        .I2(stage2[16]),
        .O(stage3[16]));
  (* SOFT_HLUTNM = "soft_lutpair10" *) 
  LUT3 #(
    .INIT(8'hB8)) 
    \out[16]_INST_0_i_2 
       (.I0(stage2[4]),
        .I1(b[2]),
        .I2(stage2[8]),
        .O(stage3[8]));
  (* SOFT_HLUTNM = "soft_lutpair11" *) 
  LUT3 #(
    .INIT(8'h10)) 
    \out[16]_INST_0_i_3 
       (.I0(b[1]),
        .I1(b[0]),
        .I2(in[0]),
        .O(stage2[0]));
  LUT5 #(
    .INIT(32'h00CCF0AA)) 
    \out[17]_INST_0 
       (.I0(stage3[17]),
        .I1(stage3[1]),
        .I2(stage3[9]),
        .I3(b[3]),
        .I4(b[4]),
        .O(out[17]));
  LUT5 #(
    .INIT(32'h11100010)) 
    \out[17]_INST_0_i_1 
       (.I0(b[2]),
        .I1(b[1]),
        .I2(in[1]),
        .I3(b[0]),
        .I4(in[0]),
        .O(stage3[1]));
  (* SOFT_HLUTNM = "soft_lutpair14" *) 
  LUT3 #(
    .INIT(8'hB8)) 
    \out[17]_INST_0_i_2 
       (.I0(stage2[5]),
        .I1(b[2]),
        .I2(stage2[9]),
        .O(stage3[9]));
  LUT6 #(
    .INIT(64'h0C0C0AFA0C0C0A0A)) 
    \out[18]_INST_0 
       (.I0(stage3[18]),
        .I1(stage3[10]),
        .I2(b[4]),
        .I3(b[2]),
        .I4(b[3]),
        .I5(stage2[2]),
        .O(out[18]));
  (* SOFT_HLUTNM = "soft_lutpair26" *) 
  LUT3 #(
    .INIT(8'hB8)) 
    \out[18]_INST_0_i_1 
       (.I0(stage2[6]),
        .I1(b[2]),
        .I2(stage2[10]),
        .O(stage3[10]));
  LUT5 #(
    .INIT(32'h30BB3088)) 
    \out[18]_INST_0_i_2 
       (.I0(in[0]),
        .I1(b[1]),
        .I2(in[1]),
        .I3(b[0]),
        .I4(in[2]),
        .O(stage2[2]));
  LUT6 #(
    .INIT(64'h0C0C0AFA0C0C0A0A)) 
    \out[19]_INST_0 
       (.I0(stage3[19]),
        .I1(stage3[11]),
        .I2(b[4]),
        .I3(b[2]),
        .I4(b[3]),
        .I5(stage2[3]),
        .O(out[19]));
  (* SOFT_HLUTNM = "soft_lutpair26" *) 
  LUT3 #(
    .INIT(8'hB8)) 
    \out[19]_INST_0_i_1 
       (.I0(stage2[15]),
        .I1(b[2]),
        .I2(stage2[19]),
        .O(stage3[19]));
  (* SOFT_HLUTNM = "soft_lutpair27" *) 
  LUT3 #(
    .INIT(8'hB8)) 
    \out[19]_INST_0_i_2 
       (.I0(stage2[7]),
        .I1(b[2]),
        .I2(stage2[11]),
        .O(stage3[11]));
  LUT6 #(
    .INIT(64'hAFA0CFCFAFA0C0C0)) 
    \out[19]_INST_0_i_3 
       (.I0(in[0]),
        .I1(in[1]),
        .I2(b[1]),
        .I3(in[2]),
        .I4(b[0]),
        .I5(in[3]),
        .O(stage2[3]));
  LUT6 #(
    .INIT(64'h0000000000008A80)) 
    \out[1]_INST_0 
       (.I0(\out[1]_INST_0_i_1_n_0 ),
        .I1(in[0]),
        .I2(b[0]),
        .I3(in[1]),
        .I4(b[1]),
        .I5(b[2]),
        .O(out[1]));
  (* SOFT_HLUTNM = "soft_lutpair7" *) 
  LUT2 #(
    .INIT(4'h1)) 
    \out[1]_INST_0_i_1 
       (.I0(b[4]),
        .I1(b[3]),
        .O(\out[1]_INST_0_i_1_n_0 ));
  (* SOFT_HLUTNM = "soft_lutpair8" *) 
  LUT5 #(
    .INIT(32'h00CCF0AA)) 
    \out[20]_INST_0 
       (.I0(stage3[20]),
        .I1(stage3[4]),
        .I2(stage3[12]),
        .I3(b[3]),
        .I4(b[4]),
        .O(out[20]));
  (* SOFT_HLUTNM = "soft_lutpair21" *) 
  LUT3 #(
    .INIT(8'hB8)) 
    \out[20]_INST_0_i_1 
       (.I0(stage2[16]),
        .I1(b[2]),
        .I2(stage2[20]),
        .O(stage3[20]));
  (* SOFT_HLUTNM = "soft_lutpair11" *) 
  LUT5 #(
    .INIT(32'h10FF1000)) 
    \out[20]_INST_0_i_2 
       (.I0(b[1]),
        .I1(b[0]),
        .I2(in[0]),
        .I3(b[2]),
        .I4(stage2[4]),
        .O(stage3[4]));
  (* SOFT_HLUTNM = "soft_lutpair22" *) 
  LUT3 #(
    .INIT(8'hB8)) 
    \out[20]_INST_0_i_3 
       (.I0(stage2[8]),
        .I1(b[2]),
        .I2(stage2[12]),
        .O(stage3[12]));
  (* SOFT_HLUTNM = "soft_lutpair17" *) 
  LUT4 #(
    .INIT(16'h2F20)) 
    \out[21]_INST_0 
       (.I0(stage3[5]),
        .I1(b[3]),
        .I2(b[4]),
        .I3(stage4[21]),
        .O(out[21]));
  LUT6 #(
    .INIT(64'h00B8FFFF00B80000)) 
    \out[21]_INST_0_i_1 
       (.I0(in[0]),
        .I1(b[0]),
        .I2(in[1]),
        .I3(b[1]),
        .I4(b[2]),
        .I5(stage2[5]),
        .O(stage3[5]));
  LUT6 #(
    .INIT(64'hFC0CFAFAFC0C0A0A)) 
    \out[21]_INST_0_i_2 
       (.I0(stage2[21]),
        .I1(stage2[17]),
        .I2(b[3]),
        .I3(stage2[9]),
        .I4(b[2]),
        .I5(stage2[13]),
        .O(stage4[21]));
  (* SOFT_HLUTNM = "soft_lutpair15" *) 
  LUT4 #(
    .INIT(16'h2F20)) 
    \out[22]_INST_0 
       (.I0(stage3[6]),
        .I1(b[3]),
        .I2(b[4]),
        .I3(stage4[22]),
        .O(out[22]));
  (* SOFT_HLUTNM = "soft_lutpair9" *) 
  LUT3 #(
    .INIT(8'hB8)) 
    \out[22]_INST_0_i_1 
       (.I0(stage2[2]),
        .I1(b[2]),
        .I2(stage2[6]),
        .O(stage3[6]));
  LUT6 #(
    .INIT(64'hFC0CFAFAFC0C0A0A)) 
    \out[22]_INST_0_i_2 
       (.I0(stage2[22]),
        .I1(stage2[18]),
        .I2(b[3]),
        .I3(stage2[10]),
        .I4(b[2]),
        .I5(stage2[14]),
        .O(stage4[22]));
  (* SOFT_HLUTNM = "soft_lutpair18" *) 
  LUT4 #(
    .INIT(16'h2F20)) 
    \out[23]_INST_0 
       (.I0(stage3[7]),
        .I1(b[3]),
        .I2(b[4]),
        .I3(stage4[23]),
        .O(out[23]));
  (* SOFT_HLUTNM = "soft_lutpair13" *) 
  LUT3 #(
    .INIT(8'hB8)) 
    \out[23]_INST_0_i_1 
       (.I0(stage2[3]),
        .I1(b[2]),
        .I2(stage2[7]),
        .O(stage3[7]));
  LUT6 #(
    .INIT(64'hFC0CFAFAFC0C0A0A)) 
    \out[23]_INST_0_i_2 
       (.I0(stage2[23]),
        .I1(stage2[19]),
        .I2(b[3]),
        .I3(stage2[11]),
        .I4(b[2]),
        .I5(stage2[15]),
        .O(stage4[23]));
  (* SOFT_HLUTNM = "soft_lutpair19" *) 
  LUT3 #(
    .INIT(8'hB8)) 
    \out[24]_INST_0 
       (.I0(stage4[8]),
        .I1(b[4]),
        .I2(stage4[24]),
        .O(out[24]));
  (* SOFT_HLUTNM = "soft_lutpair10" *) 
  LUT5 #(
    .INIT(32'h30BB3088)) 
    \out[24]_INST_0_i_1 
       (.I0(stage2[0]),
        .I1(b[3]),
        .I2(stage2[4]),
        .I3(b[2]),
        .I4(stage2[8]),
        .O(stage4[8]));
  LUT6 #(
    .INIT(64'hFC0CFAFAFC0C0A0A)) 
    \out[24]_INST_0_i_2 
       (.I0(stage2[24]),
        .I1(stage2[20]),
        .I2(b[3]),
        .I3(stage2[12]),
        .I4(b[2]),
        .I5(stage2[16]),
        .O(stage4[24]));
  (* SOFT_HLUTNM = "soft_lutpair12" *) 
  LUT5 #(
    .INIT(32'hFFE400E4)) 
    \out[25]_INST_0 
       (.I0(b[3]),
        .I1(stage3[25]),
        .I2(stage3[17]),
        .I3(b[4]),
        .I4(stage4[9]),
        .O(out[25]));
  LUT5 #(
    .INIT(32'hFFE400E4)) 
    \out[25]_INST_0_i_1 
       (.I0(b[1]),
        .I1(stage1[25]),
        .I2(stage1[23]),
        .I3(b[2]),
        .I4(stage2[21]),
        .O(stage3[25]));
  (* SOFT_HLUTNM = "soft_lutpair27" *) 
  LUT3 #(
    .INIT(8'hB8)) 
    \out[25]_INST_0_i_2 
       (.I0(stage2[13]),
        .I1(b[2]),
        .I2(stage2[17]),
        .O(stage3[17]));
  (* SOFT_HLUTNM = "soft_lutpair14" *) 
  LUT5 #(
    .INIT(32'hB8BBB888)) 
    \out[25]_INST_0_i_3 
       (.I0(stage3[1]),
        .I1(b[3]),
        .I2(stage2[5]),
        .I3(b[2]),
        .I4(stage2[9]),
        .O(stage4[9]));
  (* SOFT_HLUTNM = "soft_lutpair23" *) 
  LUT3 #(
    .INIT(8'hB8)) 
    \out[25]_INST_0_i_4 
       (.I0(in[24]),
        .I1(b[0]),
        .I2(in[25]),
        .O(stage1[25]));
  (* SOFT_HLUTNM = "soft_lutpair25" *) 
  LUT3 #(
    .INIT(8'hB8)) 
    \out[25]_INST_0_i_5 
       (.I0(in[22]),
        .I1(b[0]),
        .I2(in[23]),
        .O(stage1[23]));
  LUT6 #(
    .INIT(64'hAFA0CFCFAFA0C0C0)) 
    \out[25]_INST_0_i_6 
       (.I0(in[18]),
        .I1(in[19]),
        .I2(b[1]),
        .I3(in[20]),
        .I4(b[0]),
        .I5(in[21]),
        .O(stage2[21]));
  LUT6 #(
    .INIT(64'hAFA0CFCFAFA0C0C0)) 
    \out[25]_INST_0_i_7 
       (.I0(in[14]),
        .I1(in[15]),
        .I2(b[1]),
        .I3(in[16]),
        .I4(b[0]),
        .I5(in[17]),
        .O(stage2[17]));
  LUT6 #(
    .INIT(64'hAFA0CFCFAFA0C0C0)) 
    \out[25]_INST_0_i_8 
       (.I0(in[2]),
        .I1(in[3]),
        .I2(b[1]),
        .I3(in[4]),
        .I4(b[0]),
        .I5(in[5]),
        .O(stage2[5]));
  (* SOFT_HLUTNM = "soft_lutpair7" *) 
  LUT5 #(
    .INIT(32'hFFE400E4)) 
    \out[26]_INST_0 
       (.I0(b[3]),
        .I1(stage3[26]),
        .I2(stage3[18]),
        .I3(b[4]),
        .I4(stage4[10]),
        .O(out[26]));
  LUT5 #(
    .INIT(32'hFFE400E4)) 
    \out[26]_INST_0_i_1 
       (.I0(b[1]),
        .I1(stage1[26]),
        .I2(stage1[24]),
        .I3(b[2]),
        .I4(stage2[22]),
        .O(stage3[26]));
  (* SOFT_HLUTNM = "soft_lutpair22" *) 
  LUT3 #(
    .INIT(8'hB8)) 
    \out[26]_INST_0_i_2 
       (.I0(stage2[14]),
        .I1(b[2]),
        .I2(stage2[18]),
        .O(stage3[18]));
  (* SOFT_HLUTNM = "soft_lutpair9" *) 
  LUT5 #(
    .INIT(32'h30BB3088)) 
    \out[26]_INST_0_i_3 
       (.I0(stage2[2]),
        .I1(b[3]),
        .I2(stage2[6]),
        .I3(b[2]),
        .I4(stage2[10]),
        .O(stage4[10]));
  (* SOFT_HLUTNM = "soft_lutpair23" *) 
  LUT3 #(
    .INIT(8'hB8)) 
    \out[26]_INST_0_i_4 
       (.I0(in[25]),
        .I1(b[0]),
        .I2(in[26]),
        .O(stage1[26]));
  (* SOFT_HLUTNM = "soft_lutpair25" *) 
  LUT3 #(
    .INIT(8'hB8)) 
    \out[26]_INST_0_i_5 
       (.I0(in[23]),
        .I1(b[0]),
        .I2(in[24]),
        .O(stage1[24]));
  LUT6 #(
    .INIT(64'hAFA0CFCFAFA0C0C0)) 
    \out[26]_INST_0_i_6 
       (.I0(in[19]),
        .I1(in[20]),
        .I2(b[1]),
        .I3(in[21]),
        .I4(b[0]),
        .I5(in[22]),
        .O(stage2[22]));
  LUT6 #(
    .INIT(64'hAFA0CFCFAFA0C0C0)) 
    \out[26]_INST_0_i_7 
       (.I0(in[15]),
        .I1(in[16]),
        .I2(b[1]),
        .I3(in[17]),
        .I4(b[0]),
        .I5(in[18]),
        .O(stage2[18]));
  LUT6 #(
    .INIT(64'hAFA0CFCFAFA0C0C0)) 
    \out[26]_INST_0_i_8 
       (.I0(in[3]),
        .I1(in[4]),
        .I2(b[1]),
        .I3(in[5]),
        .I4(b[0]),
        .I5(in[6]),
        .O(stage2[6]));
  (* SOFT_HLUTNM = "soft_lutpair24" *) 
  LUT3 #(
    .INIT(8'hB8)) 
    \out[27]_INST_0 
       (.I0(stage4[11]),
        .I1(b[4]),
        .I2(stage4[27]),
        .O(out[27]));
  (* SOFT_HLUTNM = "soft_lutpair13" *) 
  LUT5 #(
    .INIT(32'h30BB3088)) 
    \out[27]_INST_0_i_1 
       (.I0(stage2[3]),
        .I1(b[3]),
        .I2(stage2[7]),
        .I3(b[2]),
        .I4(stage2[11]),
        .O(stage4[11]));
  LUT6 #(
    .INIT(64'hFC0CFAFAFC0C0A0A)) 
    \out[27]_INST_0_i_2 
       (.I0(stage2[27]),
        .I1(stage2[23]),
        .I2(b[3]),
        .I3(stage2[15]),
        .I4(b[2]),
        .I5(stage2[19]),
        .O(stage4[27]));
  LUT6 #(
    .INIT(64'hAFA0CFCFAFA0C0C0)) 
    \out[27]_INST_0_i_3 
       (.I0(in[4]),
        .I1(in[5]),
        .I2(b[1]),
        .I3(in[6]),
        .I4(b[0]),
        .I5(in[7]),
        .O(stage2[7]));
  LUT6 #(
    .INIT(64'hFC0CFAFAFC0C0A0A)) 
    \out[27]_INST_0_i_4 
       (.I0(in[27]),
        .I1(in[26]),
        .I2(b[1]),
        .I3(in[24]),
        .I4(b[0]),
        .I5(in[25]),
        .O(stage2[27]));
  LUT6 #(
    .INIT(64'hAFA0CFCFAFA0C0C0)) 
    \out[27]_INST_0_i_5 
       (.I0(in[20]),
        .I1(in[21]),
        .I2(b[1]),
        .I3(in[22]),
        .I4(b[0]),
        .I5(in[23]),
        .O(stage2[23]));
  LUT6 #(
    .INIT(64'hAFA0CFCFAFA0C0C0)) 
    \out[27]_INST_0_i_6 
       (.I0(in[16]),
        .I1(in[17]),
        .I2(b[1]),
        .I3(in[18]),
        .I4(b[0]),
        .I5(in[19]),
        .O(stage2[19]));
  (* SOFT_HLUTNM = "soft_lutpair20" *) 
  LUT3 #(
    .INIT(8'hB8)) 
    \out[28]_INST_0 
       (.I0(stage4[12]),
        .I1(b[4]),
        .I2(stage4[28]),
        .O(out[28]));
  LUT6 #(
    .INIT(64'hAFA0CFCFAFA0C0C0)) 
    \out[28]_INST_0_i_1 
       (.I0(stage2[0]),
        .I1(stage2[4]),
        .I2(b[3]),
        .I3(stage2[8]),
        .I4(b[2]),
        .I5(stage2[12]),
        .O(stage4[12]));
  LUT6 #(
    .INIT(64'hFC0CFAFAFC0C0A0A)) 
    \out[28]_INST_0_i_2 
       (.I0(stage2[28]),
        .I1(stage2[24]),
        .I2(b[3]),
        .I3(stage2[16]),
        .I4(b[2]),
        .I5(stage2[20]),
        .O(stage4[28]));
  LUT6 #(
    .INIT(64'hAFA0CFCFAFA0C0C0)) 
    \out[28]_INST_0_i_3 
       (.I0(in[1]),
        .I1(in[2]),
        .I2(b[1]),
        .I3(in[3]),
        .I4(b[0]),
        .I5(in[4]),
        .O(stage2[4]));
  LUT6 #(
    .INIT(64'hAFA0CFCFAFA0C0C0)) 
    \out[28]_INST_0_i_4 
       (.I0(in[5]),
        .I1(in[6]),
        .I2(b[1]),
        .I3(in[7]),
        .I4(b[0]),
        .I5(in[8]),
        .O(stage2[8]));
  LUT6 #(
    .INIT(64'hAFA0CFCFAFA0C0C0)) 
    \out[28]_INST_0_i_5 
       (.I0(in[9]),
        .I1(in[10]),
        .I2(b[1]),
        .I3(in[11]),
        .I4(b[0]),
        .I5(in[12]),
        .O(stage2[12]));
  LUT6 #(
    .INIT(64'hFC0CFAFAFC0C0A0A)) 
    \out[28]_INST_0_i_6 
       (.I0(in[28]),
        .I1(in[27]),
        .I2(b[1]),
        .I3(in[25]),
        .I4(b[0]),
        .I5(in[26]),
        .O(stage2[28]));
  LUT6 #(
    .INIT(64'hAFA0CFCFAFA0C0C0)) 
    \out[28]_INST_0_i_7 
       (.I0(in[21]),
        .I1(in[22]),
        .I2(b[1]),
        .I3(in[23]),
        .I4(b[0]),
        .I5(in[24]),
        .O(stage2[24]));
  LUT6 #(
    .INIT(64'hAFA0CFCFAFA0C0C0)) 
    \out[28]_INST_0_i_8 
       (.I0(in[13]),
        .I1(in[14]),
        .I2(b[1]),
        .I3(in[15]),
        .I4(b[0]),
        .I5(in[16]),
        .O(stage2[16]));
  LUT6 #(
    .INIT(64'hAFA0CFCFAFA0C0C0)) 
    \out[28]_INST_0_i_9 
       (.I0(in[17]),
        .I1(in[18]),
        .I2(b[1]),
        .I3(in[19]),
        .I4(b[0]),
        .I5(in[20]),
        .O(stage2[20]));
  (* SOFT_HLUTNM = "soft_lutpair16" *) 
  LUT4 #(
    .INIT(16'h0002)) 
    \out[2]_INST_0 
       (.I0(stage2[2]),
        .I1(b[3]),
        .I2(b[2]),
        .I3(b[4]),
        .O(out[2]));
  (* SOFT_HLUTNM = "soft_lutpair16" *) 
  LUT4 #(
    .INIT(16'h0002)) 
    \out[3]_INST_0 
       (.I0(stage2[3]),
        .I1(b[3]),
        .I2(b[2]),
        .I3(b[4]),
        .O(out[3]));
  (* SOFT_HLUTNM = "soft_lutpair8" *) 
  LUT3 #(
    .INIT(8'h10)) 
    \out[4]_INST_0 
       (.I0(b[3]),
        .I1(b[4]),
        .I2(stage3[4]),
        .O(out[4]));
  (* SOFT_HLUTNM = "soft_lutpair17" *) 
  LUT3 #(
    .INIT(8'h10)) 
    \out[5]_INST_0 
       (.I0(b[3]),
        .I1(b[4]),
        .I2(stage3[5]),
        .O(out[5]));
  (* SOFT_HLUTNM = "soft_lutpair15" *) 
  LUT3 #(
    .INIT(8'h10)) 
    \out[6]_INST_0 
       (.I0(b[3]),
        .I1(b[4]),
        .I2(stage3[6]),
        .O(out[6]));
  (* SOFT_HLUTNM = "soft_lutpair18" *) 
  LUT3 #(
    .INIT(8'h10)) 
    \out[7]_INST_0 
       (.I0(b[3]),
        .I1(b[4]),
        .I2(stage3[7]),
        .O(out[7]));
  (* SOFT_HLUTNM = "soft_lutpair19" *) 
  LUT2 #(
    .INIT(4'h2)) 
    \out[8]_INST_0 
       (.I0(stage4[8]),
        .I1(b[4]),
        .O(out[8]));
  (* SOFT_HLUTNM = "soft_lutpair12" *) 
  LUT2 #(
    .INIT(4'h2)) 
    \out[9]_INST_0 
       (.I0(stage4[9]),
        .I1(b[4]),
        .O(out[9]));
endmodule

(* MODE = "0" *) (* N = "31" *) (* S = "5" *) 
module posit_parser_f_regime_lod
   (in,
    K,
    vld);
  input [30:0]in;
  output [4:0]K;
  output vld;

  wire \<const0> ;
  wire [4:0]K;
  wire \K[0]_INST_0_i_2_n_0 ;
  wire \K[0]_INST_0_i_9_n_0 ;
  wire \K[1]_INST_0_i_1_n_0 ;
  wire \K[1]_INST_0_i_3_n_0 ;
  wire \K[1]_INST_0_i_4_n_0 ;
  wire \K[1]_INST_0_i_5_n_0 ;
  wire \K[4]_INST_0_i_2_n_0 ;
  wire [0:0]\g_group4.g_levels[0].g_nodes[10].group_shifted ;
  wire [0:0]\g_group4.g_levels[0].g_nodes[11].group_shifted ;
  wire [0:0]\g_group4.g_levels[0].g_nodes[12].group_shifted ;
  wire [0:0]\g_group4.g_levels[0].g_nodes[13].group_shifted ;
  wire [0:0]\g_group4.g_levels[0].g_nodes[14].group_shifted ;
  wire [0:0]\g_group4.g_levels[0].g_nodes[15].group_shifted ;
  wire [1:0]\g_group4.g_levels[1].g_nodes[2].selected_pos ;
  wire [3:2]\g_group4.g_levels[1].g_nodes[2].valid_child ;
  wire [3:1]\g_group4.g_levels[1].g_nodes[3].valid_child ;
  wire [2:2]\g_group4.pos_tree[2][2] ;
  wire [30:0]in;
  wire p_35_in;

  assign vld = \<const0> ;
  GND GND
       (.G(\<const0> ));
  (* SOFT_HLUTNM = "soft_lutpair0" *) 
  LUT5 #(
    .INIT(32'hB8FFB800)) 
    \K[0]_INST_0 
       (.I0(\g_group4.g_levels[0].g_nodes[15].group_shifted ),
        .I1(\g_group4.g_levels[1].g_nodes[3].valid_child [3]),
        .I2(\K[0]_INST_0_i_2_n_0 ),
        .I3(p_35_in),
        .I4(\g_group4.g_levels[1].g_nodes[2].selected_pos [0]),
        .O(K[0]));
  (* SOFT_HLUTNM = "soft_lutpair5" *) 
  LUT3 #(
    .INIT(8'h0D)) 
    \K[0]_INST_0_i_1 
       (.I0(in[28]),
        .I1(in[29]),
        .I2(in[30]),
        .O(\g_group4.g_levels[0].g_nodes[15].group_shifted ));
  LUT5 #(
    .INIT(32'hB8BBB888)) 
    \K[0]_INST_0_i_2 
       (.I0(\g_group4.g_levels[0].g_nodes[14].group_shifted ),
        .I1(\g_group4.g_levels[1].g_nodes[3].valid_child [2]),
        .I2(\g_group4.g_levels[0].g_nodes[13].group_shifted ),
        .I3(\g_group4.g_levels[1].g_nodes[3].valid_child [1]),
        .I4(\g_group4.g_levels[0].g_nodes[12].group_shifted ),
        .O(\K[0]_INST_0_i_2_n_0 ));
  LUT5 #(
    .INIT(32'hB8BBB888)) 
    \K[0]_INST_0_i_3 
       (.I0(\g_group4.g_levels[0].g_nodes[11].group_shifted ),
        .I1(\g_group4.g_levels[1].g_nodes[2].valid_child [3]),
        .I2(\g_group4.g_levels[0].g_nodes[10].group_shifted ),
        .I3(\g_group4.g_levels[1].g_nodes[2].valid_child [2]),
        .I4(\K[0]_INST_0_i_9_n_0 ),
        .O(\g_group4.g_levels[1].g_nodes[2].selected_pos [0]));
  LUT3 #(
    .INIT(8'h0D)) 
    \K[0]_INST_0_i_4 
       (.I0(in[24]),
        .I1(in[25]),
        .I2(in[26]),
        .O(\g_group4.g_levels[0].g_nodes[14].group_shifted ));
  (* SOFT_HLUTNM = "soft_lutpair4" *) 
  LUT3 #(
    .INIT(8'h0D)) 
    \K[0]_INST_0_i_5 
       (.I0(in[20]),
        .I1(in[21]),
        .I2(in[22]),
        .O(\g_group4.g_levels[0].g_nodes[13].group_shifted ));
  (* SOFT_HLUTNM = "soft_lutpair6" *) 
  LUT3 #(
    .INIT(8'h0D)) 
    \K[0]_INST_0_i_6 
       (.I0(in[16]),
        .I1(in[17]),
        .I2(in[18]),
        .O(\g_group4.g_levels[0].g_nodes[12].group_shifted ));
  (* SOFT_HLUTNM = "soft_lutpair3" *) 
  LUT3 #(
    .INIT(8'h0D)) 
    \K[0]_INST_0_i_7 
       (.I0(in[12]),
        .I1(in[13]),
        .I2(in[14]),
        .O(\g_group4.g_levels[0].g_nodes[11].group_shifted ));
  (* SOFT_HLUTNM = "soft_lutpair2" *) 
  LUT3 #(
    .INIT(8'h0D)) 
    \K[0]_INST_0_i_8 
       (.I0(in[8]),
        .I1(in[9]),
        .I2(in[10]),
        .O(\g_group4.g_levels[0].g_nodes[10].group_shifted ));
  LUT6 #(
    .INIT(64'h0F040F040F050F04)) 
    \K[0]_INST_0_i_9 
       (.I0(in[4]),
        .I1(in[3]),
        .I2(in[6]),
        .I3(in[5]),
        .I4(in[1]),
        .I5(in[2]),
        .O(\K[0]_INST_0_i_9_n_0 ));
  LUT6 #(
    .INIT(64'h1F10FFFF1F100000)) 
    \K[1]_INST_0 
       (.I0(in[30]),
        .I1(in[29]),
        .I2(\g_group4.g_levels[1].g_nodes[3].valid_child [3]),
        .I3(\K[1]_INST_0_i_1_n_0 ),
        .I4(p_35_in),
        .I5(\g_group4.g_levels[1].g_nodes[2].selected_pos [1]),
        .O(K[1]));
  (* SOFT_HLUTNM = "soft_lutpair1" *) 
  LUT5 #(
    .INIT(32'h000F000E)) 
    \K[1]_INST_0_i_1 
       (.I0(in[24]),
        .I1(in[23]),
        .I2(in[26]),
        .I3(in[25]),
        .I4(\K[1]_INST_0_i_3_n_0 ),
        .O(\K[1]_INST_0_i_1_n_0 ));
  LUT6 #(
    .INIT(64'h101F1F1F101F1010)) 
    \K[1]_INST_0_i_2 
       (.I0(in[14]),
        .I1(in[13]),
        .I2(\g_group4.g_levels[1].g_nodes[2].valid_child [3]),
        .I3(\K[1]_INST_0_i_4_n_0 ),
        .I4(\g_group4.g_levels[1].g_nodes[2].valid_child [2]),
        .I5(\K[1]_INST_0_i_5_n_0 ),
        .O(\g_group4.g_levels[1].g_nodes[2].selected_pos [1]));
  LUT6 #(
    .INIT(64'h000E000E000E000F)) 
    \K[1]_INST_0_i_3 
       (.I0(in[20]),
        .I1(in[19]),
        .I2(in[22]),
        .I3(in[21]),
        .I4(in[18]),
        .I5(in[17]),
        .O(\K[1]_INST_0_i_3_n_0 ));
  LUT2 #(
    .INIT(4'hE)) 
    \K[1]_INST_0_i_4 
       (.I0(in[9]),
        .I1(in[10]),
        .O(\K[1]_INST_0_i_4_n_0 ));
  LUT6 #(
    .INIT(64'h000E000E000E000F)) 
    \K[1]_INST_0_i_5 
       (.I0(in[4]),
        .I1(in[3]),
        .I2(in[6]),
        .I3(in[5]),
        .I4(in[1]),
        .I5(in[2]),
        .O(\K[1]_INST_0_i_5_n_0 ));
  LUT5 #(
    .INIT(32'h0DFF0D00)) 
    \K[2]_INST_0 
       (.I0(\g_group4.g_levels[1].g_nodes[3].valid_child [1]),
        .I1(\g_group4.g_levels[1].g_nodes[3].valid_child [2]),
        .I2(\g_group4.g_levels[1].g_nodes[3].valid_child [3]),
        .I3(p_35_in),
        .I4(\g_group4.pos_tree[2][2] ),
        .O(K[2]));
  (* SOFT_HLUTNM = "soft_lutpair4" *) 
  LUT4 #(
    .INIT(16'hFFFE)) 
    \K[2]_INST_0_i_1 
       (.I0(in[20]),
        .I1(in[19]),
        .I2(in[22]),
        .I3(in[21]),
        .O(\g_group4.g_levels[1].g_nodes[3].valid_child [1]));
  LUT6 #(
    .INIT(64'h00000000FFFF0001)) 
    \K[2]_INST_0_i_2 
       (.I0(in[4]),
        .I1(in[3]),
        .I2(in[6]),
        .I3(in[5]),
        .I4(\g_group4.g_levels[1].g_nodes[2].valid_child [2]),
        .I5(\g_group4.g_levels[1].g_nodes[2].valid_child [3]),
        .O(\g_group4.pos_tree[2][2] ));
  LUT5 #(
    .INIT(32'h1010101F)) 
    \K[3]_INST_0 
       (.I0(\g_group4.g_levels[1].g_nodes[3].valid_child [3]),
        .I1(\g_group4.g_levels[1].g_nodes[3].valid_child [2]),
        .I2(p_35_in),
        .I3(\g_group4.g_levels[1].g_nodes[2].valid_child [2]),
        .I4(\g_group4.g_levels[1].g_nodes[2].valid_child [3]),
        .O(K[3]));
  (* SOFT_HLUTNM = "soft_lutpair5" *) 
  LUT4 #(
    .INIT(16'hFFFE)) 
    \K[3]_INST_0_i_1 
       (.I0(in[28]),
        .I1(in[27]),
        .I2(in[30]),
        .I3(in[29]),
        .O(\g_group4.g_levels[1].g_nodes[3].valid_child [3]));
  (* SOFT_HLUTNM = "soft_lutpair1" *) 
  LUT4 #(
    .INIT(16'hFFFE)) 
    \K[3]_INST_0_i_2 
       (.I0(in[24]),
        .I1(in[23]),
        .I2(in[26]),
        .I3(in[25]),
        .O(\g_group4.g_levels[1].g_nodes[3].valid_child [2]));
  (* SOFT_HLUTNM = "soft_lutpair2" *) 
  LUT4 #(
    .INIT(16'hFFFE)) 
    \K[3]_INST_0_i_3 
       (.I0(in[8]),
        .I1(in[7]),
        .I2(in[10]),
        .I3(in[9]),
        .O(\g_group4.g_levels[1].g_nodes[2].valid_child [2]));
  (* SOFT_HLUTNM = "soft_lutpair3" *) 
  LUT4 #(
    .INIT(16'hFFFE)) 
    \K[3]_INST_0_i_4 
       (.I0(in[12]),
        .I1(in[11]),
        .I2(in[14]),
        .I3(in[13]),
        .O(\g_group4.g_levels[1].g_nodes[2].valid_child [3]));
  (* SOFT_HLUTNM = "soft_lutpair0" *) 
  LUT1 #(
    .INIT(2'h1)) 
    \K[4]_INST_0 
       (.I0(p_35_in),
        .O(K[4]));
  LUT6 #(
    .INIT(64'hFFFFFFFFFFFFFFFE)) 
    \K[4]_INST_0_i_1 
       (.I0(\g_group4.g_levels[1].g_nodes[3].valid_child [1]),
        .I1(in[16]),
        .I2(in[15]),
        .I3(\K[4]_INST_0_i_2_n_0 ),
        .I4(\g_group4.g_levels[1].g_nodes[3].valid_child [3]),
        .I5(\g_group4.g_levels[1].g_nodes[3].valid_child [2]),
        .O(p_35_in));
  (* SOFT_HLUTNM = "soft_lutpair6" *) 
  LUT2 #(
    .INIT(4'hE)) 
    \K[4]_INST_0_i_2 
       (.I0(in[17]),
        .I1(in[18]),
        .O(\K[4]_INST_0_i_2_n_0 ));
endmodule

(* CNT_W = "5" *) (* ES = "3" *) (* FRAC_MAX = "26" *) 
(* FRAC_OUT_W = "12" *) (* NB = "32" *) (* REG_W = "6" *) 
(* SF_W = "11" *) (* TAIL_W = "14" *) 
(* NotValidForBitStream *)
module posit_parser_mul_mo
   (clk,
    reset_n,
    in_valid,
    in_ready,
    p,
    out_valid,
    out_ready,
    s,
    is_zero,
    is_nar,
    sf,
    frac,
    frac_lo,
    tail_cut);
  input clk;
  input reset_n;
  input in_valid;
  output in_ready;
  input [31:0]p;
  output out_valid;
  input out_ready;
  output s;
  output is_zero;
  output is_nar;
  output [10:0]sf;
  output [11:0]frac;
  output [13:0]frac_lo;
  output tail_cut;

  wire clk;
  wire [4:0]cnt_d;
  wire [30:1]detector_in;
  wire first_regime_bit;
  wire [11:0]frac;
  wire [13:0]frac_lo;
  wire in_ready;
  wire in_valid;
  wire is_nar;
  wire is_nar_d;
  wire is_zero;
  wire is_zero_d;
  (* async_reg = "true" *) wire meta_sync1;
  wire meta_sync1_i_1_n_0;
  (* async_reg = "true" *) wire meta_sync2;
  wire out_ready;
  wire out_valid;
  wire [31:0]p;
  (* MAX_FANOUT = "16" *) (* RTL_MAX_FANOUT = "found" *) wire [4:0]p1_cnt_q;
  wire p1_first_regime_bit_q;
  wire p1_first_regime_bit_q_i_2_n_0;
  wire p1_first_regime_bit_q_i_3_n_0;
  wire p1_first_regime_bit_q_i_4_n_0;
  wire p1_first_regime_bit_q_reg_i_1_n_2;
  wire p1_first_regime_bit_q_reg_i_1_n_3;
  wire p1_first_regime_bit_q_reg_i_1_n_6;
  wire p1_first_regime_bit_q_reg_i_1_n_7;
  wire p1_is_nar_q;
  wire p1_is_zero_q;
  wire p1_is_zero_q_i_2_n_0;
  wire p1_is_zero_q_i_3_n_0;
  wire p1_is_zero_q_i_4_n_0;
  wire p1_is_zero_q_i_5_n_0;
  wire p1_is_zero_q_i_6_n_0;
  wire p1_is_zero_q_i_7_n_0;
  wire \p1_payload_seed_q[11]_i_2_n_0 ;
  wire \p1_payload_seed_q[11]_i_3_n_0 ;
  wire \p1_payload_seed_q[11]_i_4_n_0 ;
  wire \p1_payload_seed_q[11]_i_5_n_0 ;
  wire \p1_payload_seed_q[15]_i_2_n_0 ;
  wire \p1_payload_seed_q[15]_i_3_n_0 ;
  wire \p1_payload_seed_q[15]_i_4_n_0 ;
  wire \p1_payload_seed_q[15]_i_5_n_0 ;
  wire \p1_payload_seed_q[19]_i_2_n_0 ;
  wire \p1_payload_seed_q[19]_i_3_n_0 ;
  wire \p1_payload_seed_q[19]_i_4_n_0 ;
  wire \p1_payload_seed_q[19]_i_5_n_0 ;
  wire \p1_payload_seed_q[23]_i_2_n_0 ;
  wire \p1_payload_seed_q[23]_i_3_n_0 ;
  wire \p1_payload_seed_q[23]_i_4_n_0 ;
  wire \p1_payload_seed_q[23]_i_5_n_0 ;
  wire \p1_payload_seed_q[27]_i_2_n_0 ;
  wire \p1_payload_seed_q[27]_i_3_n_0 ;
  wire \p1_payload_seed_q[27]_i_4_n_0 ;
  wire \p1_payload_seed_q[27]_i_5_n_0 ;
  wire \p1_payload_seed_q[3]_i_2_n_0 ;
  wire \p1_payload_seed_q[3]_i_3_n_0 ;
  wire \p1_payload_seed_q[3]_i_4_n_0 ;
  wire \p1_payload_seed_q[3]_i_5_n_0 ;
  wire \p1_payload_seed_q[7]_i_2_n_0 ;
  wire \p1_payload_seed_q[7]_i_3_n_0 ;
  wire \p1_payload_seed_q[7]_i_4_n_0 ;
  wire \p1_payload_seed_q[7]_i_5_n_0 ;
  wire \p1_payload_seed_q_reg[11]_i_1_n_0 ;
  wire \p1_payload_seed_q_reg[11]_i_1_n_1 ;
  wire \p1_payload_seed_q_reg[11]_i_1_n_2 ;
  wire \p1_payload_seed_q_reg[11]_i_1_n_3 ;
  wire \p1_payload_seed_q_reg[11]_i_1_n_4 ;
  wire \p1_payload_seed_q_reg[11]_i_1_n_5 ;
  wire \p1_payload_seed_q_reg[11]_i_1_n_6 ;
  wire \p1_payload_seed_q_reg[11]_i_1_n_7 ;
  wire \p1_payload_seed_q_reg[15]_i_1_n_0 ;
  wire \p1_payload_seed_q_reg[15]_i_1_n_1 ;
  wire \p1_payload_seed_q_reg[15]_i_1_n_2 ;
  wire \p1_payload_seed_q_reg[15]_i_1_n_3 ;
  wire \p1_payload_seed_q_reg[15]_i_1_n_4 ;
  wire \p1_payload_seed_q_reg[15]_i_1_n_5 ;
  wire \p1_payload_seed_q_reg[15]_i_1_n_6 ;
  wire \p1_payload_seed_q_reg[15]_i_1_n_7 ;
  wire \p1_payload_seed_q_reg[19]_i_1_n_0 ;
  wire \p1_payload_seed_q_reg[19]_i_1_n_1 ;
  wire \p1_payload_seed_q_reg[19]_i_1_n_2 ;
  wire \p1_payload_seed_q_reg[19]_i_1_n_3 ;
  wire \p1_payload_seed_q_reg[19]_i_1_n_4 ;
  wire \p1_payload_seed_q_reg[19]_i_1_n_5 ;
  wire \p1_payload_seed_q_reg[19]_i_1_n_6 ;
  wire \p1_payload_seed_q_reg[19]_i_1_n_7 ;
  wire \p1_payload_seed_q_reg[23]_i_1_n_0 ;
  wire \p1_payload_seed_q_reg[23]_i_1_n_1 ;
  wire \p1_payload_seed_q_reg[23]_i_1_n_2 ;
  wire \p1_payload_seed_q_reg[23]_i_1_n_3 ;
  wire \p1_payload_seed_q_reg[23]_i_1_n_4 ;
  wire \p1_payload_seed_q_reg[23]_i_1_n_5 ;
  wire \p1_payload_seed_q_reg[23]_i_1_n_6 ;
  wire \p1_payload_seed_q_reg[23]_i_1_n_7 ;
  wire \p1_payload_seed_q_reg[27]_i_1_n_0 ;
  wire \p1_payload_seed_q_reg[27]_i_1_n_1 ;
  wire \p1_payload_seed_q_reg[27]_i_1_n_2 ;
  wire \p1_payload_seed_q_reg[27]_i_1_n_3 ;
  wire \p1_payload_seed_q_reg[27]_i_1_n_4 ;
  wire \p1_payload_seed_q_reg[27]_i_1_n_5 ;
  wire \p1_payload_seed_q_reg[27]_i_1_n_6 ;
  wire \p1_payload_seed_q_reg[27]_i_1_n_7 ;
  wire \p1_payload_seed_q_reg[3]_i_1_n_0 ;
  wire \p1_payload_seed_q_reg[3]_i_1_n_1 ;
  wire \p1_payload_seed_q_reg[3]_i_1_n_2 ;
  wire \p1_payload_seed_q_reg[3]_i_1_n_3 ;
  wire \p1_payload_seed_q_reg[3]_i_1_n_4 ;
  wire \p1_payload_seed_q_reg[3]_i_1_n_5 ;
  wire \p1_payload_seed_q_reg[3]_i_1_n_6 ;
  wire \p1_payload_seed_q_reg[3]_i_1_n_7 ;
  wire \p1_payload_seed_q_reg[7]_i_1_n_0 ;
  wire \p1_payload_seed_q_reg[7]_i_1_n_1 ;
  wire \p1_payload_seed_q_reg[7]_i_1_n_2 ;
  wire \p1_payload_seed_q_reg[7]_i_1_n_3 ;
  wire \p1_payload_seed_q_reg[7]_i_1_n_4 ;
  wire \p1_payload_seed_q_reg[7]_i_1_n_5 ;
  wire \p1_payload_seed_q_reg[7]_i_1_n_6 ;
  wire \p1_payload_seed_q_reg[7]_i_1_n_7 ;
  wire \p1_payload_seed_q_reg_n_0_[0] ;
  wire \p1_payload_seed_q_reg_n_0_[13] ;
  wire \p1_payload_seed_q_reg_n_0_[14] ;
  wire \p1_payload_seed_q_reg_n_0_[15] ;
  wire \p1_payload_seed_q_reg_n_0_[16] ;
  wire \p1_payload_seed_q_reg_n_0_[17] ;
  wire \p1_payload_seed_q_reg_n_0_[18] ;
  wire \p1_payload_seed_q_reg_n_0_[19] ;
  wire \p1_payload_seed_q_reg_n_0_[1] ;
  wire \p1_payload_seed_q_reg_n_0_[20] ;
  wire \p1_payload_seed_q_reg_n_0_[21] ;
  wire \p1_payload_seed_q_reg_n_0_[22] ;
  wire \p1_payload_seed_q_reg_n_0_[23] ;
  wire \p1_payload_seed_q_reg_n_0_[24] ;
  wire \p1_payload_seed_q_reg_n_0_[25] ;
  wire \p1_payload_seed_q_reg_n_0_[26] ;
  wire \p1_payload_seed_q_reg_n_0_[27] ;
  wire \p1_payload_seed_q_reg_n_0_[28] ;
  wire p1_s_q;
  (* MAX_FANOUT = "8" *) (* RTL_MAX_FANOUT = "found" *) wire p1_valid_q;
  wire p1_valid_q_i_1_n_0;
  wire p1_valid_q_i_2_n_0;
  wire p2_s_q_i_1_n_0;
  wire p2_tail_cut_q_i_2_n_0;
  wire p2_tail_cut_q_i_3_n_0;
  wire p2_tail_cut_q_i_4_n_0;
  wire p2_tail_cut_q_i_5_n_0;
  wire p2_tail_cut_q_i_6_n_0;
  wire p2_tail_cut_q_i_7_n_0;
  wire p2_tail_cut_q_i_8_n_0;
  wire p2_tail_cut_q_i_9_n_0;
  (* MAX_FANOUT = "8" *) (* RTL_MAX_FANOUT = "found" *) wire p2_valid_q;
  wire p2_valid_q_i_1_n_0;
  wire p_10_in;
  wire p_11_in;
  wire p_12_in;
  wire p_2_in;
  wire p_3_in;
  wire p_4_in;
  wire p_5_in;
  wire p_6_in;
  wire p_7_in;
  wire p_8_in;
  wire p_9_in;
  wire [28:0]payload;
  wire reset_n;
  wire s;
  wire [9:0]\^sf ;
  wire [10:3]sf_d;
  wire tail_cut;
  wire tail_cut_d;
  wire [3:2]NLW_p1_first_regime_bit_q_reg_i_1_CO_UNCONNECTED;
  wire [3:3]NLW_p1_first_regime_bit_q_reg_i_1_O_UNCONNECTED;
  wire NLW_u_regime_detector_vld_UNCONNECTED;

  assign sf[10] = \^sf [9];
  assign sf[9] = \^sf [9];
  assign sf[8] = \^sf [9];
  assign sf[7:0] = \^sf [7:0];
  LUT3 #(
    .INIT(8'hDF)) 
    in_ready_INST_0
       (.I0(p2_valid_q),
        .I1(out_ready),
        .I2(p1_valid_q),
        .O(in_ready));
  LUT1 #(
    .INIT(2'h1)) 
    meta_sync1_i_1
       (.I0(reset_n),
        .O(meta_sync1_i_1_n_0));
  (* ASYNC_REG *) 
  (* KEEP = "yes" *) 
  FDCE meta_sync1_reg
       (.C(clk),
        .CE(1'b1),
        .CLR(meta_sync1_i_1_n_0),
        .D(1'b1),
        .Q(meta_sync1));
  (* ASYNC_REG *) 
  (* KEEP = "yes" *) 
  FDCE meta_sync2_reg
       (.C(clk),
        .CE(1'b1),
        .CLR(meta_sync1_i_1_n_0),
        .D(meta_sync1),
        .Q(meta_sync2));
  LUT2 #(
    .INIT(4'h8)) 
    out_valid_INST_0
       (.I0(meta_sync2),
        .I1(p2_valid_q),
        .O(out_valid));
  (* MAX_FANOUT = "16" *) 
  (* RTL_MAX_FANOUT = "found" *) 
  FDRE \p1_cnt_q_reg[0] 
       (.C(clk),
        .CE(in_ready),
        .D(cnt_d[0]),
        .Q(p1_cnt_q[0]),
        .R(1'b0));
  (* MAX_FANOUT = "16" *) 
  (* RTL_MAX_FANOUT = "found" *) 
  FDRE \p1_cnt_q_reg[1] 
       (.C(clk),
        .CE(in_ready),
        .D(cnt_d[1]),
        .Q(p1_cnt_q[1]),
        .R(1'b0));
  (* MAX_FANOUT = "16" *) 
  (* RTL_MAX_FANOUT = "found" *) 
  FDRE \p1_cnt_q_reg[2] 
       (.C(clk),
        .CE(in_ready),
        .D(cnt_d[2]),
        .Q(p1_cnt_q[2]),
        .R(1'b0));
  (* MAX_FANOUT = "16" *) 
  (* RTL_MAX_FANOUT = "found" *) 
  FDRE \p1_cnt_q_reg[3] 
       (.C(clk),
        .CE(in_ready),
        .D(cnt_d[3]),
        .Q(p1_cnt_q[3]),
        .R(1'b0));
  (* MAX_FANOUT = "16" *) 
  (* RTL_MAX_FANOUT = "found" *) 
  FDRE \p1_cnt_q_reg[4] 
       (.C(clk),
        .CE(in_ready),
        .D(cnt_d[4]),
        .Q(p1_cnt_q[4]),
        .R(1'b0));
  LUT2 #(
    .INIT(4'h6)) 
    p1_first_regime_bit_q_i_2
       (.I0(p[31]),
        .I1(p[30]),
        .O(p1_first_regime_bit_q_i_2_n_0));
  LUT2 #(
    .INIT(4'h6)) 
    p1_first_regime_bit_q_i_3
       (.I0(p[31]),
        .I1(p[29]),
        .O(p1_first_regime_bit_q_i_3_n_0));
  LUT2 #(
    .INIT(4'h6)) 
    p1_first_regime_bit_q_i_4
       (.I0(p[31]),
        .I1(p[28]),
        .O(p1_first_regime_bit_q_i_4_n_0));
  FDRE p1_first_regime_bit_q_reg
       (.C(clk),
        .CE(in_ready),
        .D(first_regime_bit),
        .Q(p1_first_regime_bit_q),
        .R(1'b0));
  (* ADDER_THRESHOLD = "35" *) 
  CARRY4 p1_first_regime_bit_q_reg_i_1
       (.CI(\p1_payload_seed_q_reg[27]_i_1_n_0 ),
        .CO({NLW_p1_first_regime_bit_q_reg_i_1_CO_UNCONNECTED[3:2],p1_first_regime_bit_q_reg_i_1_n_2,p1_first_regime_bit_q_reg_i_1_n_3}),
        .CYINIT(1'b0),
        .DI({1'b0,1'b0,1'b0,1'b0}),
        .O({NLW_p1_first_regime_bit_q_reg_i_1_O_UNCONNECTED[3],first_regime_bit,p1_first_regime_bit_q_reg_i_1_n_6,p1_first_regime_bit_q_reg_i_1_n_7}),
        .S({1'b0,p1_first_regime_bit_q_i_2_n_0,p1_first_regime_bit_q_i_3_n_0,p1_first_regime_bit_q_i_4_n_0}));
  (* SOFT_HLUTNM = "soft_lutpair28" *) 
  LUT4 #(
    .INIT(16'h0800)) 
    p1_is_nar_q_i_1
       (.I0(p1_is_zero_q_i_2_n_0),
        .I1(p[31]),
        .I2(p[30]),
        .I3(p1_is_zero_q_i_3_n_0),
        .O(is_nar_d));
  FDRE p1_is_nar_q_reg
       (.C(clk),
        .CE(in_ready),
        .D(is_nar_d),
        .Q(p1_is_nar_q),
        .R(1'b0));
  (* SOFT_HLUTNM = "soft_lutpair28" *) 
  LUT4 #(
    .INIT(16'h0200)) 
    p1_is_zero_q_i_1
       (.I0(p1_is_zero_q_i_2_n_0),
        .I1(p[30]),
        .I2(p[31]),
        .I3(p1_is_zero_q_i_3_n_0),
        .O(is_zero_d));
  LUT6 #(
    .INIT(64'h0000000000008000)) 
    p1_is_zero_q_i_2
       (.I0(p1_is_zero_q_i_4_n_0),
        .I1(p1_is_zero_q_i_5_n_0),
        .I2(p1_is_zero_q_i_6_n_0),
        .I3(p1_is_zero_q_i_7_n_0),
        .I4(p[0]),
        .I5(p[1]),
        .O(p1_is_zero_q_i_2_n_0));
  LUT4 #(
    .INIT(16'h0001)) 
    p1_is_zero_q_i_3
       (.I0(p[27]),
        .I1(p[26]),
        .I2(p[29]),
        .I3(p[28]),
        .O(p1_is_zero_q_i_3_n_0));
  LUT6 #(
    .INIT(64'h0000000000000001)) 
    p1_is_zero_q_i_4
       (.I0(p[22]),
        .I1(p[23]),
        .I2(p[20]),
        .I3(p[21]),
        .I4(p[25]),
        .I5(p[24]),
        .O(p1_is_zero_q_i_4_n_0));
  LUT6 #(
    .INIT(64'h0000000000000001)) 
    p1_is_zero_q_i_5
       (.I0(p[16]),
        .I1(p[17]),
        .I2(p[14]),
        .I3(p[15]),
        .I4(p[19]),
        .I5(p[18]),
        .O(p1_is_zero_q_i_5_n_0));
  LUT6 #(
    .INIT(64'h0000000000000001)) 
    p1_is_zero_q_i_6
       (.I0(p[10]),
        .I1(p[11]),
        .I2(p[8]),
        .I3(p[9]),
        .I4(p[13]),
        .I5(p[12]),
        .O(p1_is_zero_q_i_6_n_0));
  LUT6 #(
    .INIT(64'h0000000000000001)) 
    p1_is_zero_q_i_7
       (.I0(p[4]),
        .I1(p[5]),
        .I2(p[2]),
        .I3(p[3]),
        .I4(p[7]),
        .I5(p[6]),
        .O(p1_is_zero_q_i_7_n_0));
  FDRE p1_is_zero_q_reg
       (.C(clk),
        .CE(in_ready),
        .D(is_zero_d),
        .Q(p1_is_zero_q),
        .R(1'b0));
  LUT2 #(
    .INIT(4'h6)) 
    \p1_payload_seed_q[11]_i_2 
       (.I0(p[31]),
        .I1(p[11]),
        .O(\p1_payload_seed_q[11]_i_2_n_0 ));
  LUT2 #(
    .INIT(4'h6)) 
    \p1_payload_seed_q[11]_i_3 
       (.I0(p[31]),
        .I1(p[10]),
        .O(\p1_payload_seed_q[11]_i_3_n_0 ));
  LUT2 #(
    .INIT(4'h6)) 
    \p1_payload_seed_q[11]_i_4 
       (.I0(p[31]),
        .I1(p[9]),
        .O(\p1_payload_seed_q[11]_i_4_n_0 ));
  LUT2 #(
    .INIT(4'h6)) 
    \p1_payload_seed_q[11]_i_5 
       (.I0(p[31]),
        .I1(p[8]),
        .O(\p1_payload_seed_q[11]_i_5_n_0 ));
  LUT2 #(
    .INIT(4'h6)) 
    \p1_payload_seed_q[15]_i_2 
       (.I0(p[31]),
        .I1(p[15]),
        .O(\p1_payload_seed_q[15]_i_2_n_0 ));
  LUT2 #(
    .INIT(4'h6)) 
    \p1_payload_seed_q[15]_i_3 
       (.I0(p[31]),
        .I1(p[14]),
        .O(\p1_payload_seed_q[15]_i_3_n_0 ));
  LUT2 #(
    .INIT(4'h6)) 
    \p1_payload_seed_q[15]_i_4 
       (.I0(p[31]),
        .I1(p[13]),
        .O(\p1_payload_seed_q[15]_i_4_n_0 ));
  LUT2 #(
    .INIT(4'h6)) 
    \p1_payload_seed_q[15]_i_5 
       (.I0(p[31]),
        .I1(p[12]),
        .O(\p1_payload_seed_q[15]_i_5_n_0 ));
  LUT2 #(
    .INIT(4'h6)) 
    \p1_payload_seed_q[19]_i_2 
       (.I0(p[31]),
        .I1(p[19]),
        .O(\p1_payload_seed_q[19]_i_2_n_0 ));
  LUT2 #(
    .INIT(4'h6)) 
    \p1_payload_seed_q[19]_i_3 
       (.I0(p[31]),
        .I1(p[18]),
        .O(\p1_payload_seed_q[19]_i_3_n_0 ));
  LUT2 #(
    .INIT(4'h6)) 
    \p1_payload_seed_q[19]_i_4 
       (.I0(p[31]),
        .I1(p[17]),
        .O(\p1_payload_seed_q[19]_i_4_n_0 ));
  LUT2 #(
    .INIT(4'h6)) 
    \p1_payload_seed_q[19]_i_5 
       (.I0(p[31]),
        .I1(p[16]),
        .O(\p1_payload_seed_q[19]_i_5_n_0 ));
  LUT2 #(
    .INIT(4'h6)) 
    \p1_payload_seed_q[23]_i_2 
       (.I0(p[31]),
        .I1(p[23]),
        .O(\p1_payload_seed_q[23]_i_2_n_0 ));
  LUT2 #(
    .INIT(4'h6)) 
    \p1_payload_seed_q[23]_i_3 
       (.I0(p[31]),
        .I1(p[22]),
        .O(\p1_payload_seed_q[23]_i_3_n_0 ));
  LUT2 #(
    .INIT(4'h6)) 
    \p1_payload_seed_q[23]_i_4 
       (.I0(p[31]),
        .I1(p[21]),
        .O(\p1_payload_seed_q[23]_i_4_n_0 ));
  LUT2 #(
    .INIT(4'h6)) 
    \p1_payload_seed_q[23]_i_5 
       (.I0(p[31]),
        .I1(p[20]),
        .O(\p1_payload_seed_q[23]_i_5_n_0 ));
  LUT2 #(
    .INIT(4'h6)) 
    \p1_payload_seed_q[27]_i_2 
       (.I0(p[31]),
        .I1(p[27]),
        .O(\p1_payload_seed_q[27]_i_2_n_0 ));
  LUT2 #(
    .INIT(4'h6)) 
    \p1_payload_seed_q[27]_i_3 
       (.I0(p[31]),
        .I1(p[26]),
        .O(\p1_payload_seed_q[27]_i_3_n_0 ));
  LUT2 #(
    .INIT(4'h6)) 
    \p1_payload_seed_q[27]_i_4 
       (.I0(p[31]),
        .I1(p[25]),
        .O(\p1_payload_seed_q[27]_i_4_n_0 ));
  LUT2 #(
    .INIT(4'h6)) 
    \p1_payload_seed_q[27]_i_5 
       (.I0(p[31]),
        .I1(p[24]),
        .O(\p1_payload_seed_q[27]_i_5_n_0 ));
  LUT2 #(
    .INIT(4'h6)) 
    \p1_payload_seed_q[3]_i_2 
       (.I0(p[31]),
        .I1(p[3]),
        .O(\p1_payload_seed_q[3]_i_2_n_0 ));
  LUT2 #(
    .INIT(4'h6)) 
    \p1_payload_seed_q[3]_i_3 
       (.I0(p[31]),
        .I1(p[2]),
        .O(\p1_payload_seed_q[3]_i_3_n_0 ));
  LUT2 #(
    .INIT(4'h6)) 
    \p1_payload_seed_q[3]_i_4 
       (.I0(p[31]),
        .I1(p[1]),
        .O(\p1_payload_seed_q[3]_i_4_n_0 ));
  LUT1 #(
    .INIT(2'h2)) 
    \p1_payload_seed_q[3]_i_5 
       (.I0(p[0]),
        .O(\p1_payload_seed_q[3]_i_5_n_0 ));
  LUT2 #(
    .INIT(4'h6)) 
    \p1_payload_seed_q[7]_i_2 
       (.I0(p[31]),
        .I1(p[7]),
        .O(\p1_payload_seed_q[7]_i_2_n_0 ));
  LUT2 #(
    .INIT(4'h6)) 
    \p1_payload_seed_q[7]_i_3 
       (.I0(p[31]),
        .I1(p[6]),
        .O(\p1_payload_seed_q[7]_i_3_n_0 ));
  LUT2 #(
    .INIT(4'h6)) 
    \p1_payload_seed_q[7]_i_4 
       (.I0(p[31]),
        .I1(p[5]),
        .O(\p1_payload_seed_q[7]_i_4_n_0 ));
  LUT2 #(
    .INIT(4'h6)) 
    \p1_payload_seed_q[7]_i_5 
       (.I0(p[31]),
        .I1(p[4]),
        .O(\p1_payload_seed_q[7]_i_5_n_0 ));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p1_payload_seed_q_reg[0] 
       (.C(clk),
        .CE(in_ready),
        .D(\p1_payload_seed_q_reg[3]_i_1_n_7 ),
        .Q(\p1_payload_seed_q_reg_n_0_[0] ),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p1_payload_seed_q_reg[10] 
       (.C(clk),
        .CE(in_ready),
        .D(\p1_payload_seed_q_reg[11]_i_1_n_5 ),
        .Q(p_10_in),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p1_payload_seed_q_reg[11] 
       (.C(clk),
        .CE(in_ready),
        .D(\p1_payload_seed_q_reg[11]_i_1_n_4 ),
        .Q(p_11_in),
        .R(1'b0));
  (* ADDER_THRESHOLD = "35" *) 
  CARRY4 \p1_payload_seed_q_reg[11]_i_1 
       (.CI(\p1_payload_seed_q_reg[7]_i_1_n_0 ),
        .CO({\p1_payload_seed_q_reg[11]_i_1_n_0 ,\p1_payload_seed_q_reg[11]_i_1_n_1 ,\p1_payload_seed_q_reg[11]_i_1_n_2 ,\p1_payload_seed_q_reg[11]_i_1_n_3 }),
        .CYINIT(1'b0),
        .DI({1'b0,1'b0,1'b0,1'b0}),
        .O({\p1_payload_seed_q_reg[11]_i_1_n_4 ,\p1_payload_seed_q_reg[11]_i_1_n_5 ,\p1_payload_seed_q_reg[11]_i_1_n_6 ,\p1_payload_seed_q_reg[11]_i_1_n_7 }),
        .S({\p1_payload_seed_q[11]_i_2_n_0 ,\p1_payload_seed_q[11]_i_3_n_0 ,\p1_payload_seed_q[11]_i_4_n_0 ,\p1_payload_seed_q[11]_i_5_n_0 }));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p1_payload_seed_q_reg[12] 
       (.C(clk),
        .CE(in_ready),
        .D(\p1_payload_seed_q_reg[15]_i_1_n_7 ),
        .Q(p_12_in),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p1_payload_seed_q_reg[13] 
       (.C(clk),
        .CE(in_ready),
        .D(\p1_payload_seed_q_reg[15]_i_1_n_6 ),
        .Q(\p1_payload_seed_q_reg_n_0_[13] ),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p1_payload_seed_q_reg[14] 
       (.C(clk),
        .CE(in_ready),
        .D(\p1_payload_seed_q_reg[15]_i_1_n_5 ),
        .Q(\p1_payload_seed_q_reg_n_0_[14] ),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p1_payload_seed_q_reg[15] 
       (.C(clk),
        .CE(in_ready),
        .D(\p1_payload_seed_q_reg[15]_i_1_n_4 ),
        .Q(\p1_payload_seed_q_reg_n_0_[15] ),
        .R(1'b0));
  (* ADDER_THRESHOLD = "35" *) 
  CARRY4 \p1_payload_seed_q_reg[15]_i_1 
       (.CI(\p1_payload_seed_q_reg[11]_i_1_n_0 ),
        .CO({\p1_payload_seed_q_reg[15]_i_1_n_0 ,\p1_payload_seed_q_reg[15]_i_1_n_1 ,\p1_payload_seed_q_reg[15]_i_1_n_2 ,\p1_payload_seed_q_reg[15]_i_1_n_3 }),
        .CYINIT(1'b0),
        .DI({1'b0,1'b0,1'b0,1'b0}),
        .O({\p1_payload_seed_q_reg[15]_i_1_n_4 ,\p1_payload_seed_q_reg[15]_i_1_n_5 ,\p1_payload_seed_q_reg[15]_i_1_n_6 ,\p1_payload_seed_q_reg[15]_i_1_n_7 }),
        .S({\p1_payload_seed_q[15]_i_2_n_0 ,\p1_payload_seed_q[15]_i_3_n_0 ,\p1_payload_seed_q[15]_i_4_n_0 ,\p1_payload_seed_q[15]_i_5_n_0 }));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p1_payload_seed_q_reg[16] 
       (.C(clk),
        .CE(in_ready),
        .D(\p1_payload_seed_q_reg[19]_i_1_n_7 ),
        .Q(\p1_payload_seed_q_reg_n_0_[16] ),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p1_payload_seed_q_reg[17] 
       (.C(clk),
        .CE(in_ready),
        .D(\p1_payload_seed_q_reg[19]_i_1_n_6 ),
        .Q(\p1_payload_seed_q_reg_n_0_[17] ),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p1_payload_seed_q_reg[18] 
       (.C(clk),
        .CE(in_ready),
        .D(\p1_payload_seed_q_reg[19]_i_1_n_5 ),
        .Q(\p1_payload_seed_q_reg_n_0_[18] ),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p1_payload_seed_q_reg[19] 
       (.C(clk),
        .CE(in_ready),
        .D(\p1_payload_seed_q_reg[19]_i_1_n_4 ),
        .Q(\p1_payload_seed_q_reg_n_0_[19] ),
        .R(1'b0));
  (* ADDER_THRESHOLD = "35" *) 
  CARRY4 \p1_payload_seed_q_reg[19]_i_1 
       (.CI(\p1_payload_seed_q_reg[15]_i_1_n_0 ),
        .CO({\p1_payload_seed_q_reg[19]_i_1_n_0 ,\p1_payload_seed_q_reg[19]_i_1_n_1 ,\p1_payload_seed_q_reg[19]_i_1_n_2 ,\p1_payload_seed_q_reg[19]_i_1_n_3 }),
        .CYINIT(1'b0),
        .DI({1'b0,1'b0,1'b0,1'b0}),
        .O({\p1_payload_seed_q_reg[19]_i_1_n_4 ,\p1_payload_seed_q_reg[19]_i_1_n_5 ,\p1_payload_seed_q_reg[19]_i_1_n_6 ,\p1_payload_seed_q_reg[19]_i_1_n_7 }),
        .S({\p1_payload_seed_q[19]_i_2_n_0 ,\p1_payload_seed_q[19]_i_3_n_0 ,\p1_payload_seed_q[19]_i_4_n_0 ,\p1_payload_seed_q[19]_i_5_n_0 }));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p1_payload_seed_q_reg[1] 
       (.C(clk),
        .CE(in_ready),
        .D(\p1_payload_seed_q_reg[3]_i_1_n_6 ),
        .Q(\p1_payload_seed_q_reg_n_0_[1] ),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p1_payload_seed_q_reg[20] 
       (.C(clk),
        .CE(in_ready),
        .D(\p1_payload_seed_q_reg[23]_i_1_n_7 ),
        .Q(\p1_payload_seed_q_reg_n_0_[20] ),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p1_payload_seed_q_reg[21] 
       (.C(clk),
        .CE(in_ready),
        .D(\p1_payload_seed_q_reg[23]_i_1_n_6 ),
        .Q(\p1_payload_seed_q_reg_n_0_[21] ),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p1_payload_seed_q_reg[22] 
       (.C(clk),
        .CE(in_ready),
        .D(\p1_payload_seed_q_reg[23]_i_1_n_5 ),
        .Q(\p1_payload_seed_q_reg_n_0_[22] ),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p1_payload_seed_q_reg[23] 
       (.C(clk),
        .CE(in_ready),
        .D(\p1_payload_seed_q_reg[23]_i_1_n_4 ),
        .Q(\p1_payload_seed_q_reg_n_0_[23] ),
        .R(1'b0));
  (* ADDER_THRESHOLD = "35" *) 
  CARRY4 \p1_payload_seed_q_reg[23]_i_1 
       (.CI(\p1_payload_seed_q_reg[19]_i_1_n_0 ),
        .CO({\p1_payload_seed_q_reg[23]_i_1_n_0 ,\p1_payload_seed_q_reg[23]_i_1_n_1 ,\p1_payload_seed_q_reg[23]_i_1_n_2 ,\p1_payload_seed_q_reg[23]_i_1_n_3 }),
        .CYINIT(1'b0),
        .DI({1'b0,1'b0,1'b0,1'b0}),
        .O({\p1_payload_seed_q_reg[23]_i_1_n_4 ,\p1_payload_seed_q_reg[23]_i_1_n_5 ,\p1_payload_seed_q_reg[23]_i_1_n_6 ,\p1_payload_seed_q_reg[23]_i_1_n_7 }),
        .S({\p1_payload_seed_q[23]_i_2_n_0 ,\p1_payload_seed_q[23]_i_3_n_0 ,\p1_payload_seed_q[23]_i_4_n_0 ,\p1_payload_seed_q[23]_i_5_n_0 }));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p1_payload_seed_q_reg[24] 
       (.C(clk),
        .CE(in_ready),
        .D(\p1_payload_seed_q_reg[27]_i_1_n_7 ),
        .Q(\p1_payload_seed_q_reg_n_0_[24] ),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p1_payload_seed_q_reg[25] 
       (.C(clk),
        .CE(in_ready),
        .D(\p1_payload_seed_q_reg[27]_i_1_n_6 ),
        .Q(\p1_payload_seed_q_reg_n_0_[25] ),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p1_payload_seed_q_reg[26] 
       (.C(clk),
        .CE(in_ready),
        .D(\p1_payload_seed_q_reg[27]_i_1_n_5 ),
        .Q(\p1_payload_seed_q_reg_n_0_[26] ),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p1_payload_seed_q_reg[27] 
       (.C(clk),
        .CE(in_ready),
        .D(\p1_payload_seed_q_reg[27]_i_1_n_4 ),
        .Q(\p1_payload_seed_q_reg_n_0_[27] ),
        .R(1'b0));
  (* ADDER_THRESHOLD = "35" *) 
  CARRY4 \p1_payload_seed_q_reg[27]_i_1 
       (.CI(\p1_payload_seed_q_reg[23]_i_1_n_0 ),
        .CO({\p1_payload_seed_q_reg[27]_i_1_n_0 ,\p1_payload_seed_q_reg[27]_i_1_n_1 ,\p1_payload_seed_q_reg[27]_i_1_n_2 ,\p1_payload_seed_q_reg[27]_i_1_n_3 }),
        .CYINIT(1'b0),
        .DI({1'b0,1'b0,1'b0,1'b0}),
        .O({\p1_payload_seed_q_reg[27]_i_1_n_4 ,\p1_payload_seed_q_reg[27]_i_1_n_5 ,\p1_payload_seed_q_reg[27]_i_1_n_6 ,\p1_payload_seed_q_reg[27]_i_1_n_7 }),
        .S({\p1_payload_seed_q[27]_i_2_n_0 ,\p1_payload_seed_q[27]_i_3_n_0 ,\p1_payload_seed_q[27]_i_4_n_0 ,\p1_payload_seed_q[27]_i_5_n_0 }));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p1_payload_seed_q_reg[28] 
       (.C(clk),
        .CE(in_ready),
        .D(p1_first_regime_bit_q_reg_i_1_n_7),
        .Q(\p1_payload_seed_q_reg_n_0_[28] ),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p1_payload_seed_q_reg[2] 
       (.C(clk),
        .CE(in_ready),
        .D(\p1_payload_seed_q_reg[3]_i_1_n_5 ),
        .Q(p_2_in),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p1_payload_seed_q_reg[3] 
       (.C(clk),
        .CE(in_ready),
        .D(\p1_payload_seed_q_reg[3]_i_1_n_4 ),
        .Q(p_3_in),
        .R(1'b0));
  (* ADDER_THRESHOLD = "35" *) 
  CARRY4 \p1_payload_seed_q_reg[3]_i_1 
       (.CI(1'b0),
        .CO({\p1_payload_seed_q_reg[3]_i_1_n_0 ,\p1_payload_seed_q_reg[3]_i_1_n_1 ,\p1_payload_seed_q_reg[3]_i_1_n_2 ,\p1_payload_seed_q_reg[3]_i_1_n_3 }),
        .CYINIT(1'b0),
        .DI({1'b0,1'b0,1'b0,p[31]}),
        .O({\p1_payload_seed_q_reg[3]_i_1_n_4 ,\p1_payload_seed_q_reg[3]_i_1_n_5 ,\p1_payload_seed_q_reg[3]_i_1_n_6 ,\p1_payload_seed_q_reg[3]_i_1_n_7 }),
        .S({\p1_payload_seed_q[3]_i_2_n_0 ,\p1_payload_seed_q[3]_i_3_n_0 ,\p1_payload_seed_q[3]_i_4_n_0 ,\p1_payload_seed_q[3]_i_5_n_0 }));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p1_payload_seed_q_reg[4] 
       (.C(clk),
        .CE(in_ready),
        .D(\p1_payload_seed_q_reg[7]_i_1_n_7 ),
        .Q(p_4_in),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p1_payload_seed_q_reg[5] 
       (.C(clk),
        .CE(in_ready),
        .D(\p1_payload_seed_q_reg[7]_i_1_n_6 ),
        .Q(p_5_in),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p1_payload_seed_q_reg[6] 
       (.C(clk),
        .CE(in_ready),
        .D(\p1_payload_seed_q_reg[7]_i_1_n_5 ),
        .Q(p_6_in),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p1_payload_seed_q_reg[7] 
       (.C(clk),
        .CE(in_ready),
        .D(\p1_payload_seed_q_reg[7]_i_1_n_4 ),
        .Q(p_7_in),
        .R(1'b0));
  (* ADDER_THRESHOLD = "35" *) 
  CARRY4 \p1_payload_seed_q_reg[7]_i_1 
       (.CI(\p1_payload_seed_q_reg[3]_i_1_n_0 ),
        .CO({\p1_payload_seed_q_reg[7]_i_1_n_0 ,\p1_payload_seed_q_reg[7]_i_1_n_1 ,\p1_payload_seed_q_reg[7]_i_1_n_2 ,\p1_payload_seed_q_reg[7]_i_1_n_3 }),
        .CYINIT(1'b0),
        .DI({1'b0,1'b0,1'b0,1'b0}),
        .O({\p1_payload_seed_q_reg[7]_i_1_n_4 ,\p1_payload_seed_q_reg[7]_i_1_n_5 ,\p1_payload_seed_q_reg[7]_i_1_n_6 ,\p1_payload_seed_q_reg[7]_i_1_n_7 }),
        .S({\p1_payload_seed_q[7]_i_2_n_0 ,\p1_payload_seed_q[7]_i_3_n_0 ,\p1_payload_seed_q[7]_i_4_n_0 ,\p1_payload_seed_q[7]_i_5_n_0 }));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p1_payload_seed_q_reg[8] 
       (.C(clk),
        .CE(in_ready),
        .D(\p1_payload_seed_q_reg[11]_i_1_n_7 ),
        .Q(p_8_in),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p1_payload_seed_q_reg[9] 
       (.C(clk),
        .CE(in_ready),
        .D(\p1_payload_seed_q_reg[11]_i_1_n_6 ),
        .Q(p_9_in),
        .R(1'b0));
  FDRE p1_s_q_reg
       (.C(clk),
        .CE(in_ready),
        .D(p[31]),
        .Q(p1_s_q),
        .R(1'b0));
  LUT5 #(
    .INIT(32'hAEAAA2AA)) 
    p1_valid_q_i_1
       (.I0(in_valid),
        .I1(p2_valid_q),
        .I2(out_ready),
        .I3(p1_valid_q),
        .I4(p1_valid_q),
        .O(p1_valid_q_i_1_n_0));
  LUT1 #(
    .INIT(2'h1)) 
    p1_valid_q_i_2
       (.I0(meta_sync2),
        .O(p1_valid_q_i_2_n_0));
  (* MAX_FANOUT = "8" *) 
  (* RTL_MAX_FANOUT = "found" *) 
  FDCE p1_valid_q_reg
       (.C(clk),
        .CE(1'b1),
        .CLR(p1_valid_q_i_2_n_0),
        .D(p1_valid_q_i_1_n_0),
        .Q(p1_valid_q));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_frac_lo_q_reg[0] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(payload[0]),
        .Q(frac_lo[0]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_frac_lo_q_reg[10] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(payload[10]),
        .Q(frac_lo[10]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_frac_lo_q_reg[11] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(payload[11]),
        .Q(frac_lo[11]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_frac_lo_q_reg[12] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(payload[12]),
        .Q(frac_lo[12]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_frac_lo_q_reg[13] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(payload[13]),
        .Q(frac_lo[13]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_frac_lo_q_reg[1] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(payload[1]),
        .Q(frac_lo[1]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_frac_lo_q_reg[2] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(payload[2]),
        .Q(frac_lo[2]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_frac_lo_q_reg[3] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(payload[3]),
        .Q(frac_lo[3]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_frac_lo_q_reg[4] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(payload[4]),
        .Q(frac_lo[4]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_frac_lo_q_reg[5] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(payload[5]),
        .Q(frac_lo[5]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_frac_lo_q_reg[6] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(payload[6]),
        .Q(frac_lo[6]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_frac_lo_q_reg[7] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(payload[7]),
        .Q(frac_lo[7]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_frac_lo_q_reg[8] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(payload[8]),
        .Q(frac_lo[8]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_frac_lo_q_reg[9] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(payload[9]),
        .Q(frac_lo[9]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_frac_q_reg[0] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(payload[14]),
        .Q(frac[0]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_frac_q_reg[10] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(payload[24]),
        .Q(frac[10]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_frac_q_reg[11] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(payload[25]),
        .Q(frac[11]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_frac_q_reg[1] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(payload[15]),
        .Q(frac[1]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_frac_q_reg[2] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(payload[16]),
        .Q(frac[2]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_frac_q_reg[3] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(payload[17]),
        .Q(frac[3]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_frac_q_reg[4] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(payload[18]),
        .Q(frac[4]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_frac_q_reg[5] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(payload[19]),
        .Q(frac[5]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_frac_q_reg[6] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(payload[20]),
        .Q(frac[6]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_frac_q_reg[7] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(payload[21]),
        .Q(frac[7]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_frac_q_reg[8] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(payload[22]),
        .Q(frac[8]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_frac_q_reg[9] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(payload[23]),
        .Q(frac[9]),
        .R(1'b0));
  FDRE p2_is_nar_q_reg
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(p1_is_nar_q),
        .Q(is_nar),
        .R(1'b0));
  FDRE p2_is_zero_q_reg
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(p1_is_zero_q),
        .Q(is_zero),
        .R(1'b0));
  LUT2 #(
    .INIT(4'hB)) 
    p2_s_q_i_1
       (.I0(out_ready),
        .I1(p2_valid_q),
        .O(p2_s_q_i_1_n_0));
  FDRE p2_s_q_reg
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(p1_s_q),
        .Q(s),
        .R(1'b0));
  (* SOFT_HLUTNM = "soft_lutpair31" *) 
  LUT3 #(
    .INIT(8'h01)) 
    \p2_sf_q[10]_i_1 
       (.I0(p1_is_zero_q),
        .I1(p1_is_nar_q),
        .I2(p1_first_regime_bit_q),
        .O(sf_d[10]));
  (* SOFT_HLUTNM = "soft_lutpair29" *) 
  LUT4 #(
    .INIT(16'h1001)) 
    \p2_sf_q[3]_i_1 
       (.I0(p1_is_zero_q),
        .I1(p1_is_nar_q),
        .I2(p1_cnt_q[0]),
        .I3(p1_first_regime_bit_q),
        .O(sf_d[3]));
  (* SOFT_HLUTNM = "soft_lutpair29" *) 
  LUT4 #(
    .INIT(16'h1001)) 
    \p2_sf_q[4]_i_1 
       (.I0(p1_is_zero_q),
        .I1(p1_is_nar_q),
        .I2(p1_cnt_q[1]),
        .I3(p1_first_regime_bit_q),
        .O(sf_d[4]));
  (* SOFT_HLUTNM = "soft_lutpair30" *) 
  LUT4 #(
    .INIT(16'h1001)) 
    \p2_sf_q[5]_i_1 
       (.I0(p1_is_zero_q),
        .I1(p1_is_nar_q),
        .I2(p1_cnt_q[2]),
        .I3(p1_first_regime_bit_q),
        .O(sf_d[5]));
  (* SOFT_HLUTNM = "soft_lutpair30" *) 
  LUT4 #(
    .INIT(16'h1001)) 
    \p2_sf_q[6]_i_1 
       (.I0(p1_is_zero_q),
        .I1(p1_is_nar_q),
        .I2(p1_cnt_q[3]),
        .I3(p1_first_regime_bit_q),
        .O(sf_d[6]));
  (* SOFT_HLUTNM = "soft_lutpair31" *) 
  LUT4 #(
    .INIT(16'h1001)) 
    \p2_sf_q[7]_i_1 
       (.I0(p1_is_zero_q),
        .I1(p1_is_nar_q),
        .I2(p1_cnt_q[4]),
        .I3(p1_first_regime_bit_q),
        .O(sf_d[7]));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_sf_q_reg[0] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(payload[26]),
        .Q(\^sf [0]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_sf_q_reg[10] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(sf_d[10]),
        .Q(\^sf [9]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_sf_q_reg[1] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(payload[27]),
        .Q(\^sf [1]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_sf_q_reg[2] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(payload[28]),
        .Q(\^sf [2]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_sf_q_reg[3] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(sf_d[3]),
        .Q(\^sf [3]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_sf_q_reg[4] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(sf_d[4]),
        .Q(\^sf [4]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_sf_q_reg[5] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(sf_d[5]),
        .Q(\^sf [5]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_sf_q_reg[6] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(sf_d[6]),
        .Q(\^sf [6]),
        .R(1'b0));
  (* EXTRACT_RESET = 0 *) 
  FDRE \p2_sf_q_reg[7] 
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(sf_d[7]),
        .Q(\^sf [7]),
        .R(1'b0));
  LUT6 #(
    .INIT(64'h00000000BBBBFFBF)) 
    p2_tail_cut_q_i_1
       (.I0(p2_tail_cut_q_i_2_n_0),
        .I1(p2_tail_cut_q_i_3_n_0),
        .I2(p2_tail_cut_q_i_4_n_0),
        .I3(p2_tail_cut_q_i_5_n_0),
        .I4(p1_cnt_q[3]),
        .I5(p1_cnt_q[4]),
        .O(tail_cut_d));
  LUT6 #(
    .INIT(64'hFFFFFFFFAAAAFFAE)) 
    p2_tail_cut_q_i_2
       (.I0(p2_tail_cut_q_i_6_n_0),
        .I1(\p1_payload_seed_q_reg_n_0_[1] ),
        .I2(p1_cnt_q[0]),
        .I3(\p1_payload_seed_q_reg_n_0_[0] ),
        .I4(p1_cnt_q[1]),
        .I5(p2_tail_cut_q_i_7_n_0),
        .O(p2_tail_cut_q_i_2_n_0));
  LUT6 #(
    .INIT(64'hEE00EE00FE00FFFF)) 
    p2_tail_cut_q_i_3
       (.I0(p1_cnt_q[2]),
        .I1(p1_cnt_q[1]),
        .I2(p1_cnt_q[0]),
        .I3(p1_cnt_q[3]),
        .I4(p_5_in),
        .I5(p_4_in),
        .O(p2_tail_cut_q_i_3_n_0));
  LUT5 #(
    .INIT(32'h0000F111)) 
    p2_tail_cut_q_i_4
       (.I0(p_7_in),
        .I1(p_8_in),
        .I2(p1_cnt_q[1]),
        .I3(p1_cnt_q[2]),
        .I4(p2_tail_cut_q_i_8_n_0),
        .O(p2_tail_cut_q_i_4_n_0));
  LUT5 #(
    .INIT(32'hFFFF1500)) 
    p2_tail_cut_q_i_5
       (.I0(p1_cnt_q[2]),
        .I1(p1_cnt_q[1]),
        .I2(p1_cnt_q[0]),
        .I3(p_11_in),
        .I4(p2_tail_cut_q_i_9_n_0),
        .O(p2_tail_cut_q_i_5_n_0));
  LUT5 #(
    .INIT(32'h0222AAAA)) 
    p2_tail_cut_q_i_6
       (.I0(p_3_in),
        .I1(p1_cnt_q[2]),
        .I2(p1_cnt_q[1]),
        .I3(p1_cnt_q[0]),
        .I4(p1_cnt_q[3]),
        .O(p2_tail_cut_q_i_6_n_0));
  LUT5 #(
    .INIT(32'h77777770)) 
    p2_tail_cut_q_i_7
       (.I0(p1_cnt_q[3]),
        .I1(p1_cnt_q[2]),
        .I2(\p1_payload_seed_q_reg_n_0_[0] ),
        .I3(\p1_payload_seed_q_reg_n_0_[1] ),
        .I4(p_2_in),
        .O(p2_tail_cut_q_i_7_n_0));
  LUT5 #(
    .INIT(32'hFFFF44F4)) 
    p2_tail_cut_q_i_8
       (.I0(p1_cnt_q[2]),
        .I1(p_10_in),
        .I2(p_7_in),
        .I3(p1_cnt_q[0]),
        .I4(p_6_in),
        .O(p2_tail_cut_q_i_8_n_0));
  LUT6 #(
    .INIT(64'h0F0F0FFF000C000E)) 
    p2_tail_cut_q_i_9
       (.I0(\p1_payload_seed_q_reg_n_0_[13] ),
        .I1(p_12_in),
        .I2(p1_cnt_q[2]),
        .I3(p1_cnt_q[1]),
        .I4(p1_cnt_q[0]),
        .I5(p_9_in),
        .O(p2_tail_cut_q_i_9_n_0));
  FDRE p2_tail_cut_q_reg
       (.C(clk),
        .CE(p2_s_q_i_1_n_0),
        .D(tail_cut_d),
        .Q(tail_cut),
        .R(1'b0));
  LUT4 #(
    .INIT(16'hBA8A)) 
    p2_valid_q_i_1
       (.I0(p1_valid_q),
        .I1(out_ready),
        .I2(p2_valid_q),
        .I3(p2_valid_q),
        .O(p2_valid_q_i_1_n_0));
  (* MAX_FANOUT = "8" *) 
  (* RTL_MAX_FANOUT = "found" *) 
  FDCE p2_valid_q_reg
       (.C(clk),
        .CE(1'b1),
        .CLR(p1_valid_q_i_2_n_0),
        .D(p2_valid_q_i_1_n_0),
        .Q(p2_valid_q));
  dyn_left_shifter u_align_payload
       (.b(p1_cnt_q),
        .in({\p1_payload_seed_q_reg_n_0_[28] ,\p1_payload_seed_q_reg_n_0_[27] ,\p1_payload_seed_q_reg_n_0_[26] ,\p1_payload_seed_q_reg_n_0_[25] ,\p1_payload_seed_q_reg_n_0_[24] ,\p1_payload_seed_q_reg_n_0_[23] ,\p1_payload_seed_q_reg_n_0_[22] ,\p1_payload_seed_q_reg_n_0_[21] ,\p1_payload_seed_q_reg_n_0_[20] ,\p1_payload_seed_q_reg_n_0_[19] ,\p1_payload_seed_q_reg_n_0_[18] ,\p1_payload_seed_q_reg_n_0_[17] ,\p1_payload_seed_q_reg_n_0_[16] ,\p1_payload_seed_q_reg_n_0_[15] ,\p1_payload_seed_q_reg_n_0_[14] ,\p1_payload_seed_q_reg_n_0_[13] ,p_12_in,p_11_in,p_10_in,p_9_in,p_8_in,p_7_in,p_6_in,p_5_in,p_4_in,p_3_in,p_2_in,\p1_payload_seed_q_reg_n_0_[1] ,\p1_payload_seed_q_reg_n_0_[0] }),
        .out(payload));
  (* MODE = "0" *) 
  (* N = "31" *) 
  (* S = "5" *) 
  posit_parser_f_regime_lod u_regime_detector
       (.K(cnt_d),
        .in({detector_in,1'b1}),
        .vld(NLW_u_regime_detector_vld_UNCONNECTED));
  (* SOFT_HLUTNM = "soft_lutpair32" *) 
  LUT2 #(
    .INIT(4'h6)) 
    u_regime_detector_i_1
       (.I0(first_regime_bit),
        .I1(p1_first_regime_bit_q_reg_i_1_n_6),
        .O(detector_in[30]));
  (* SOFT_HLUTNM = "soft_lutpair36" *) 
  LUT2 #(
    .INIT(4'h6)) 
    u_regime_detector_i_10
       (.I0(\p1_payload_seed_q_reg[23]_i_1_n_6 ),
        .I1(\p1_payload_seed_q_reg[23]_i_1_n_7 ),
        .O(detector_in[21]));
  (* SOFT_HLUTNM = "soft_lutpair37" *) 
  LUT2 #(
    .INIT(4'h6)) 
    u_regime_detector_i_11
       (.I0(\p1_payload_seed_q_reg[23]_i_1_n_7 ),
        .I1(\p1_payload_seed_q_reg[19]_i_1_n_4 ),
        .O(detector_in[20]));
  (* SOFT_HLUTNM = "soft_lutpair37" *) 
  LUT2 #(
    .INIT(4'h6)) 
    u_regime_detector_i_12
       (.I0(\p1_payload_seed_q_reg[19]_i_1_n_4 ),
        .I1(\p1_payload_seed_q_reg[19]_i_1_n_5 ),
        .O(detector_in[19]));
  (* SOFT_HLUTNM = "soft_lutpair38" *) 
  LUT2 #(
    .INIT(4'h6)) 
    u_regime_detector_i_13
       (.I0(\p1_payload_seed_q_reg[19]_i_1_n_5 ),
        .I1(\p1_payload_seed_q_reg[19]_i_1_n_6 ),
        .O(detector_in[18]));
  (* SOFT_HLUTNM = "soft_lutpair38" *) 
  LUT2 #(
    .INIT(4'h6)) 
    u_regime_detector_i_14
       (.I0(\p1_payload_seed_q_reg[19]_i_1_n_6 ),
        .I1(\p1_payload_seed_q_reg[19]_i_1_n_7 ),
        .O(detector_in[17]));
  (* SOFT_HLUTNM = "soft_lutpair39" *) 
  LUT2 #(
    .INIT(4'h6)) 
    u_regime_detector_i_15
       (.I0(\p1_payload_seed_q_reg[19]_i_1_n_7 ),
        .I1(\p1_payload_seed_q_reg[15]_i_1_n_4 ),
        .O(detector_in[16]));
  (* SOFT_HLUTNM = "soft_lutpair39" *) 
  LUT2 #(
    .INIT(4'h6)) 
    u_regime_detector_i_16
       (.I0(\p1_payload_seed_q_reg[15]_i_1_n_4 ),
        .I1(\p1_payload_seed_q_reg[15]_i_1_n_5 ),
        .O(detector_in[15]));
  (* SOFT_HLUTNM = "soft_lutpair40" *) 
  LUT2 #(
    .INIT(4'h6)) 
    u_regime_detector_i_17
       (.I0(\p1_payload_seed_q_reg[15]_i_1_n_5 ),
        .I1(\p1_payload_seed_q_reg[15]_i_1_n_6 ),
        .O(detector_in[14]));
  (* SOFT_HLUTNM = "soft_lutpair40" *) 
  LUT2 #(
    .INIT(4'h6)) 
    u_regime_detector_i_18
       (.I0(\p1_payload_seed_q_reg[15]_i_1_n_6 ),
        .I1(\p1_payload_seed_q_reg[15]_i_1_n_7 ),
        .O(detector_in[13]));
  (* SOFT_HLUTNM = "soft_lutpair41" *) 
  LUT2 #(
    .INIT(4'h6)) 
    u_regime_detector_i_19
       (.I0(\p1_payload_seed_q_reg[15]_i_1_n_7 ),
        .I1(\p1_payload_seed_q_reg[11]_i_1_n_4 ),
        .O(detector_in[12]));
  (* SOFT_HLUTNM = "soft_lutpair32" *) 
  LUT2 #(
    .INIT(4'h6)) 
    u_regime_detector_i_2
       (.I0(p1_first_regime_bit_q_reg_i_1_n_6),
        .I1(p1_first_regime_bit_q_reg_i_1_n_7),
        .O(detector_in[29]));
  (* SOFT_HLUTNM = "soft_lutpair41" *) 
  LUT2 #(
    .INIT(4'h6)) 
    u_regime_detector_i_20
       (.I0(\p1_payload_seed_q_reg[11]_i_1_n_4 ),
        .I1(\p1_payload_seed_q_reg[11]_i_1_n_5 ),
        .O(detector_in[11]));
  (* SOFT_HLUTNM = "soft_lutpair42" *) 
  LUT2 #(
    .INIT(4'h6)) 
    u_regime_detector_i_21
       (.I0(\p1_payload_seed_q_reg[11]_i_1_n_5 ),
        .I1(\p1_payload_seed_q_reg[11]_i_1_n_6 ),
        .O(detector_in[10]));
  (* SOFT_HLUTNM = "soft_lutpair42" *) 
  LUT2 #(
    .INIT(4'h6)) 
    u_regime_detector_i_22
       (.I0(\p1_payload_seed_q_reg[11]_i_1_n_6 ),
        .I1(\p1_payload_seed_q_reg[11]_i_1_n_7 ),
        .O(detector_in[9]));
  (* SOFT_HLUTNM = "soft_lutpair43" *) 
  LUT2 #(
    .INIT(4'h6)) 
    u_regime_detector_i_23
       (.I0(\p1_payload_seed_q_reg[11]_i_1_n_7 ),
        .I1(\p1_payload_seed_q_reg[7]_i_1_n_4 ),
        .O(detector_in[8]));
  (* SOFT_HLUTNM = "soft_lutpair43" *) 
  LUT2 #(
    .INIT(4'h6)) 
    u_regime_detector_i_24
       (.I0(\p1_payload_seed_q_reg[7]_i_1_n_4 ),
        .I1(\p1_payload_seed_q_reg[7]_i_1_n_5 ),
        .O(detector_in[7]));
  (* SOFT_HLUTNM = "soft_lutpair44" *) 
  LUT2 #(
    .INIT(4'h6)) 
    u_regime_detector_i_25
       (.I0(\p1_payload_seed_q_reg[7]_i_1_n_5 ),
        .I1(\p1_payload_seed_q_reg[7]_i_1_n_6 ),
        .O(detector_in[6]));
  (* SOFT_HLUTNM = "soft_lutpair44" *) 
  LUT2 #(
    .INIT(4'h6)) 
    u_regime_detector_i_26
       (.I0(\p1_payload_seed_q_reg[7]_i_1_n_6 ),
        .I1(\p1_payload_seed_q_reg[7]_i_1_n_7 ),
        .O(detector_in[5]));
  (* SOFT_HLUTNM = "soft_lutpair45" *) 
  LUT2 #(
    .INIT(4'h6)) 
    u_regime_detector_i_27
       (.I0(\p1_payload_seed_q_reg[7]_i_1_n_7 ),
        .I1(\p1_payload_seed_q_reg[3]_i_1_n_4 ),
        .O(detector_in[4]));
  (* SOFT_HLUTNM = "soft_lutpair45" *) 
  LUT2 #(
    .INIT(4'h6)) 
    u_regime_detector_i_28
       (.I0(\p1_payload_seed_q_reg[3]_i_1_n_4 ),
        .I1(\p1_payload_seed_q_reg[3]_i_1_n_5 ),
        .O(detector_in[3]));
  (* SOFT_HLUTNM = "soft_lutpair46" *) 
  LUT2 #(
    .INIT(4'h6)) 
    u_regime_detector_i_29
       (.I0(\p1_payload_seed_q_reg[3]_i_1_n_5 ),
        .I1(\p1_payload_seed_q_reg[3]_i_1_n_6 ),
        .O(detector_in[2]));
  (* SOFT_HLUTNM = "soft_lutpair33" *) 
  LUT2 #(
    .INIT(4'h6)) 
    u_regime_detector_i_3
       (.I0(p1_first_regime_bit_q_reg_i_1_n_7),
        .I1(\p1_payload_seed_q_reg[27]_i_1_n_4 ),
        .O(detector_in[28]));
  (* SOFT_HLUTNM = "soft_lutpair46" *) 
  LUT2 #(
    .INIT(4'h6)) 
    u_regime_detector_i_30
       (.I0(\p1_payload_seed_q_reg[3]_i_1_n_6 ),
        .I1(\p1_payload_seed_q_reg[3]_i_1_n_7 ),
        .O(detector_in[1]));
  (* SOFT_HLUTNM = "soft_lutpair33" *) 
  LUT2 #(
    .INIT(4'h6)) 
    u_regime_detector_i_4
       (.I0(\p1_payload_seed_q_reg[27]_i_1_n_4 ),
        .I1(\p1_payload_seed_q_reg[27]_i_1_n_5 ),
        .O(detector_in[27]));
  (* SOFT_HLUTNM = "soft_lutpair34" *) 
  LUT2 #(
    .INIT(4'h6)) 
    u_regime_detector_i_5
       (.I0(\p1_payload_seed_q_reg[27]_i_1_n_5 ),
        .I1(\p1_payload_seed_q_reg[27]_i_1_n_6 ),
        .O(detector_in[26]));
  (* SOFT_HLUTNM = "soft_lutpair34" *) 
  LUT2 #(
    .INIT(4'h6)) 
    u_regime_detector_i_6
       (.I0(\p1_payload_seed_q_reg[27]_i_1_n_6 ),
        .I1(\p1_payload_seed_q_reg[27]_i_1_n_7 ),
        .O(detector_in[25]));
  (* SOFT_HLUTNM = "soft_lutpair35" *) 
  LUT2 #(
    .INIT(4'h6)) 
    u_regime_detector_i_7
       (.I0(\p1_payload_seed_q_reg[27]_i_1_n_7 ),
        .I1(\p1_payload_seed_q_reg[23]_i_1_n_4 ),
        .O(detector_in[24]));
  (* SOFT_HLUTNM = "soft_lutpair35" *) 
  LUT2 #(
    .INIT(4'h6)) 
    u_regime_detector_i_8
       (.I0(\p1_payload_seed_q_reg[23]_i_1_n_4 ),
        .I1(\p1_payload_seed_q_reg[23]_i_1_n_5 ),
        .O(detector_in[23]));
  (* SOFT_HLUTNM = "soft_lutpair36" *) 
  LUT2 #(
    .INIT(4'h6)) 
    u_regime_detector_i_9
       (.I0(\p1_payload_seed_q_reg[23]_i_1_n_5 ),
        .I1(\p1_payload_seed_q_reg[23]_i_1_n_6 ),
        .O(detector_in[22]));
endmodule
`ifndef GLBL
`define GLBL
`timescale  1 ps / 1 ps

module glbl ();

    parameter ROC_WIDTH = 100000;
    parameter TOC_WIDTH = 0;
    parameter GRES_WIDTH = 10000;
    parameter GRES_START = 10000;

//--------   STARTUP Globals --------------
    wire GSR;
    wire GTS;
    wire GWE;
    wire PRLD;
    wire GRESTORE;
    tri1 p_up_tmp;
    tri (weak1, strong0) PLL_LOCKG = p_up_tmp;

    wire PROGB_GLBL;
    wire CCLKO_GLBL;
    wire FCSBO_GLBL;
    wire [3:0] DO_GLBL;
    wire [3:0] DI_GLBL;
   
    reg GSR_int;
    reg GTS_int;
    reg PRLD_int;
    reg GRESTORE_int;

//--------   JTAG Globals --------------
    wire JTAG_TDO_GLBL;
    wire JTAG_TCK_GLBL;
    wire JTAG_TDI_GLBL;
    wire JTAG_TMS_GLBL;
    wire JTAG_TRST_GLBL;

    reg JTAG_CAPTURE_GLBL;
    reg JTAG_RESET_GLBL;
    reg JTAG_SHIFT_GLBL;
    reg JTAG_UPDATE_GLBL;
    reg JTAG_RUNTEST_GLBL;

    reg JTAG_SEL1_GLBL = 0;
    reg JTAG_SEL2_GLBL = 0 ;
    reg JTAG_SEL3_GLBL = 0;
    reg JTAG_SEL4_GLBL = 0;

    reg JTAG_USER_TDO1_GLBL = 1'bz;
    reg JTAG_USER_TDO2_GLBL = 1'bz;
    reg JTAG_USER_TDO3_GLBL = 1'bz;
    reg JTAG_USER_TDO4_GLBL = 1'bz;

    assign (strong1, weak0) GSR = GSR_int;
    assign (strong1, weak0) GTS = GTS_int;
    assign (weak1, weak0) PRLD = PRLD_int;
    assign (strong1, weak0) GRESTORE = GRESTORE_int;

    initial begin
	GSR_int = 1'b1;
	PRLD_int = 1'b1;
	#(ROC_WIDTH)
	GSR_int = 1'b0;
	PRLD_int = 1'b0;
    end

    initial begin
	GTS_int = 1'b1;
	#(TOC_WIDTH)
	GTS_int = 1'b0;
    end

    initial begin 
	GRESTORE_int = 1'b0;
	#(GRES_START);
	GRESTORE_int = 1'b1;
	#(GRES_WIDTH);
	GRESTORE_int = 1'b0;
    end

endmodule
`endif
