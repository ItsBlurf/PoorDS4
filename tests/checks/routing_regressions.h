/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Included only by the host routing harness. */
static void setup(unsigned first){
 memset(g_game_bridge_slot_seq,0,sizeof g_game_bridge_slot_seq);
 memset(g_game_bridge_slot_packets,0,sizeof g_game_bridge_slot_packets);
 g_game_bridge_direct_seq=g_game_bridge_direct_packets=0;
 reader_error_mask=frozen_mask=reject_write=unstable=0;
 memset(&focus,0,sizeof focus);
 memset(table_memory,0,sizeof table_memory);native_present=0;
 int32_t handles[4]={-1,-1,-1,-1};uint32_t sony[4]={0},matches[4]={0};
 handles[first]=0x05000700+first;matches[first]=1;
 initialize(handles[first],first,handles,sony,matches);
 full_game.client_binding_magic=POORDS4_CLIENT_BINDING_MAGIC;
 full_game.client_table=(intptr_t)table_memory;full_game.client_stride=0x5c8;
 full_game.client_primary_slot=first;game.slots[0].reserved[2]=POORDS4_CLIENT_BINDING_MAGIC;
 for(int i=0;i<4;i++){g_game_reader_slots[i]=-1;full_game.client_users[i]=-1;}
 full_game.client_users[first]=11;full_game.client_users[1-first]=22;g_game_reader_slots[1-first]=1;
 live_client(first,0x5c8,11,0x05000700+first,0);
 live_client(1-first,0x5c8,22,0x05000700+1-first,0);
 reader_available_mask=2;
 make_neutral_connected_pad(&primary);primary.buttons=0x4000;primary.timestamp=700;primary.count=3;
 secondary=primary; secondary.buttons=0x80;secondary.timestamp=900;
}
static PoorDS4GameBridgeStatus status;
static void feed(unsigned slot) {feed_multi_controller_slots(99,1,42,(intptr_t)&game,1,slot,&status,&focus);}
static int partial_joins(void){
 int tested=0,bad=0;
 for (int mix=0;mix<=1;mix++)for(int n=2;n<=4-mix;n++){
  int runs=0,lost=0,all=0,none=0,partial=0;
  for(int i=1;i<=n;i++)for(int j=1;j<=(n>=3?n:1);j++)for(int k=1;k<=(n==4?n:1);k++){
   if(i==1 || (n>2 && (j==1 || j==i)) || (n==4 && (k==1 || k==i || k==j)))continue;
   int ordering[4]={1,i,j,k};
   for(unsigned mask=0;mask<(1u<<(n-1));mask++){
    setup(0);memset(table_memory,0,sizeof table_memory);native_present=mix;
    for(int slot=0;slot<4;slot++)g_reader_users[slot]=slot<n?(slot+1)*11:-1;
    if(mix)live_client(0,fixture_stride,55,0x05000700,1);
    for(int slot=0;slot<n;slot++)if(!slot || (mask&(1u<<(slot-1))))live_client(slot+mix,fixture_stride,11*ordering[slot],0x05000700+slot+mix,0);
    int32_t h=-1,index=-1,handles[4]={-1,-1,-1,-1},users[4];uint32_t sony[4]={0},matches[4]={0};
    CHECK(game_bridge_select_pad_handle(42,table_address-0x20018,1,11,mix,-1,&h,&index,handles,sony,matches)==0);
    int endpoint=game_bridge_prepare_client_bindings(11,&h,&index,handles,sony,matches,users);
    CHECK(endpoint==mix);
    initialize(h,index,handles,sony,matches);
    full_game.client_binding_magic=POORDS4_CLIENT_BINDING_MAGIC;
    full_game.client_table=(intptr_t)table_memory;full_game.client_stride=fixture_stride;
    full_game.client_primary_slot=(unsigned)endpoint;game.slots[0].reserved[2]=POORDS4_CLIENT_BINDING_MAGIC;
    memcpy(full_game.client_users,users,sizeof users);
    for(int slot=0;slot<n;slot++)live_client(slot+mix,fixture_stride,11*ordering[slot],0x05000700+slot+mix,0);
    reader_available_mask=14;
    make_neutral_connected_pad(&tertiary);tertiary.buttons=0x2000;
    make_neutral_connected_pad(&quaternary);quaternary.buttons=0x1000;
    CHECK(publish_game_pad(&focus,42,(intptr_t)&game,endpoint,&primary,0)==0);
    feed(endpoint);
    int missing=0;
    for(int slot=0;slot<n;slot++){
      int endpoint2=game_bridge_find_slot(&game,0x05000700+slot+mix);
      if(endpoint2<0 || users[endpoint2]!=ordering[slot]*11){missing++;continue;}
      ScePadData sample;
      const ScePadData *expected[4]={&primary,&secondary,&tertiary,&quaternary};
      CHECK(read(0,0x05000700+slot+mix,&sample)==0 && sample.connected &&
            sample.buttons==expected[ordering[slot]-1]->buttons);
    }
    tested++;runs++;
    if(missing){
     bad++;lost++;
     if(mask==0)none++;else if(mask+1==(1u<<(n-1)))all++;else partial++;
    }
   }
  }
  printf("ds4=%d ds5=%d tested=%d layouts_with_lost_users=%d initially_no_secondaries=%d initially_partial=%d initially_all=%d\n",n,mix,runs,lost,none,partial,all);
 }
 printf("stride=%x matrix_total=%d layouts_with_lost_users=%d\n",fixture_stride,tested,bad);
 CHECK(tested==68 && !bad);
 return 0;
}
static int trigger_rebind(void) {
 setup(0);
 PoorDS4PadSource source={11,0,0x1100,1};
 g_reader_users[0]=11;g_reader_users[1]=22;g_reader_users[2]=g_reader_users[3]=-1;
 CHECK(publish_game_pad(&focus,42,(intptr_t)&game,0,&primary,0)==0);
 feed(0);
 full_game.magic=POORDS4_TRIGGER_ARGS_MAGIC;
 full_game.effect_magic=POORDS4_EFFECT_ARGS_MAGIC;
 full_game.fp_get_trigger_effect_state=(intptr_t)get_trigger;
 full_game.fp_set_trigger_effect=(intptr_t)set_trigger;
 int h1=0x05000701,h2=0x05000702;
 int32_t state[2]={0};
 CHECK(game_pad_get_trigger_effect_state_stub(h1,state,&game)==0);
 int initial=state[0];PoorDS4TriggerParam command={0};
 command.mask=1;command.commands[0].mode=1;command.commands[0].data[0]=4;command.commands[0].data[1]=3;
 CHECK(game_pad_set_trigger_effect_stub(h1,&command,&game)==0);
 CHECK(game_pad_get_trigger_effect_state_stub(h1,state,&game)==0);
 int requested=state[0];
 g_reader_users[1]=33;live_client(1,0x5c8,0,0,0);
 CHECK(wireless_ds4_game_bridge_rebind_readers(42,(intptr_t)&game,&source)==0);
 live_client(2,0x5c8,33,h2,0);
 feed(0);
 CHECK(game_bridge_find_slot(&game,h2)==1);
 CHECK(game_pad_get_trigger_effect_state_stub(h2,state,&game)==0);
 printf("before_request=%d user22_requested=%d user33_without_request=%d\n",initial,requested,state[0]);
 CHECK(initial==0 && requested==1 && state[0]==initial);
 return 0;
}
static int swap_check(void){
 int cases=0;
 for(int first=0;first<=1;first++)for(int ss=0;ss<2;ss++)for(int dev=0;dev<2;dev++)for(int kind=0;kind<5;kind++){
  unsigned stride=ss?0x548:0x5c8;
  setup(first);memset(table_memory,0,sizeof table_memory);
  full_game.client_stride=stride;
  int h=0x05000700,k=0x05000701;
  live_client(first,stride,11,h,0);live_client(1-first,stride,22,k,0);
  g_reader_users[0]=11;g_reader_users[1]=22;g_reader_users[2]=g_reader_users[3]=-1;
  PoorDS4PadSource source={11,0,0x1100,1}; ScePadData sample={0};
  CHECK(!publish_game_pad(&focus,42,(intptr_t)&game,first,&primary,0));feed(first);
  CHECK(read(kind,h,&sample)>=0 && sample.buttons==primary.buttons);
  live_client(first,stride,11,h,1);native_present=1;native.connected=1;native.buttons=0x20;
  uint32_t device=dev?0x0df2054c:0x0ce6054c;
  memcpy(table_memory+first*stride+0x60,&device,4);
  CHECK(read(kind,h,&sample)>=0 && sample.buttons==native.buttons);
  uint32_t down=0;
  memcpy(table_memory+first*stride+0x18,&down,4);
  native.connected=0;native.buttons=0;
  /* The transfer must also work without a manual reader reset. */
  primary.timestamp++;CHECK(!publish_game_pad(&focus,42,(intptr_t)&game,first,&primary,0));
  CHECK(read(kind,h,&sample)>=0 && sample.connected && sample.buttons==primary.buttons);
  game.slots[first].active=0;CHECK(game_bridge_find_slot(&game,h)<0);
  game.slots[first].active=1;game.slots[first].is_simulated=1;
  CHECK(game_bridge_find_slot(&game,h)<0);game.slots[first].is_simulated=0;
  CHECK(!wireless_ds4_game_bridge_rebind_readers(42,(intptr_t)&game,&source));
  primary.timestamp++;CHECK(!publish_game_pad(&focus,42,(intptr_t)&game,first,&primary,0));
  CHECK(read(kind,h,&sample)>=0 && sample.connected && sample.buttons==primary.buttons);
  unsigned char info[28];
  CHECK(!game_pad_get_controller_info_stub(h,info,&game) && info[12]==1);
  /* A game may keep a separate disconnected accessory during a
   * same-profile handoff. Check both higher and lower accessory indexes. */
  for (int ix=0;ix<2;ix++){
    int special=0x05000700+(ix?3:0);
    int standard=0x05000700+(ix?0:3);
    int32_t port=2;
    live_client(first,stride,11,standard,1);
    memcpy(table_memory+first*stride+0x60,&device,4);
    memcpy(table_memory+first*stride+0x18,&down,4);
    live_client(3,stride,11,special,0);
    memcpy(table_memory+3*stride+0x28,&port,4);
    CHECK(game_bridge_find_slot(&game,standard)==first);
    CHECK(game_bridge_find_slot(&game,special)<0);
    CHECK(game_bridge_find_slot(&game,k)==1-first);
    /* A second ordinary client must still block stale native recovery. */
    memcpy(table_memory+3*stride+0x28,&down,4);
    CHECK(game_bridge_find_slot(&game,standard)<0);
    live_client(3,stride,0,0,0);
  }
  live_client(first,stride,11,h,1);
  memcpy(table_memory+first*stride+0x60,&device,4);
  memcpy(table_memory+first*stride+0x18,&down,4);
  /* No stale native client can shadow another client, even at a lower index. */
  live_client(3,stride,11,0x05000703,0);
  CHECK(game_bridge_find_slot(&game,h)<0 && game_bridge_find_slot(&game,0x05000703)==first);
  live_client(3,stride,11,0x05000703,1);
  CHECK(game_bridge_find_slot(&game,h)<0);
  live_client(3,stride,0,0,0);
  CHECK(game_bridge_find_slot(&game,h)==first);
  live_client(first,stride,11,h,1);
  native.connected=1;native.buttons=0x20;
  CHECK(read(kind,h,&sample)>=0 && sample.buttons==native.buttons);
  CHECK(read(kind,k,&sample)>=0 && sample.connected && sample.buttons==secondary.buttons);
  live_client(first,stride,11,h,0);
  primary.timestamp++;CHECK(!publish_game_pad(&focus,42,(intptr_t)&game,first,&primary,0));
  CHECK(read(kind,h,&sample)>=0 && sample.connected && sample.buttons==primary.buttons);
  native.connected=1;native.buttons=0x20;cases++;
 }
 printf("swap controls=%d native preserved, same user recovers after native disconnect, secondary unaffected, cleared identity recovers\n",cases);
 return 0;
}
static int delivery_errors(void) {
 ScePadData pad;
 const int h0=0x05000700,h1=0x05000701;
 for(int frames=1;frames<=2;frames++){
  setup(1);for(int i=0;i<frames;i++)feed(1);
  CHECK(read(0,h0,&pad)==0 && pad.connected && pad.buttons==0x80);
  reader_available_mask=0;feed(1);
  CHECK(!game.slots[0].active && read(0,h0,&pad)==0 && !pad.connected && !pad.buttons);
 }
 setup(0);feed(0);
 CHECK(read(2,h1,&pad)==1);
 frozen_mask=2;feed(0);CHECK(read(2,h1,&pad)==0 && pad.connected);
 frozen_mask=0;reader_error_mask=2;feed(0);
 CHECK(read(0,h1,&pad)==0 && pad.connected);
 for(int i=0;i<7;i++)feed(0);
 release_stale_game_inputs(&focus,42,(intptr_t)&game);
 CHECK(read(0,h1,&pad)==0 && pad.connected && !pad.buttons);
 reader_error_mask=0;feed(0);CHECK(read(0,h1,&pad)==0 && pad.buttons==0x80);
 reader_available_mask=0;reject_write=1;feed(0);
 CHECK(focus.slots[1].fed);
 reject_write=0;feed(0);
 CHECK(!focus.slots[1].fed && read(0,h1,&pad)==0 && !pad.connected);
 setup(0);
 secondary.leftStick.x=134;secondary.touchData.fingers=1;
 secondary.touchData.touch[0].finger=1;secondary.touchData.touch[0].y=941;
 feed(0);
 CHECK(read(0,h1,&pad)==0 && pad.leftStick.x==128 && pad.touchData.touch[0].y==1079);
 focus.blocked=1;reject_write=1;feed(0);CHECK(focus.slots[1].write_failures==1);
 reject_write=0;release_stale_game_inputs(&focus,42,(intptr_t)&game);
 CHECK(read(0,h1,&pad)==0 && pad.connected && pad.buttons==0 && pad.touchData.fingers==0);
 setup(0);primary.buttons=0xf00;
 CHECK(publish_game_pad(&focus,42,(intptr_t)&game,0,&primary,0)==0);
 for(int i=0;i<128;i++)CHECK(read(0,h0,&pad)==0);
 CHECK(!game.reset_requested);
 PoorDS4ResetHold hold={0};
 for(int i=0;i<100;i++){primary.timestamp++;CHECK(!poords4_reset_sample(&hold,&primary));}
 primary.timestamp++;primary.buttons=0;CHECK(!poords4_reset_sample(&hold,&primary));
 primary.buttons=0xf00;primary.timestamp++;
 for(int i=0;i<100;i++)CHECK(!poords4_reset_sample(&hold,&primary));
 CHECK(hold.ticks==1);
 int requests=0;
 for(int i=0;i<180;i++){primary.timestamp++;requests+=poords4_reset_sample(&hold,&primary);}
 CHECK(requests==1);
 unstable=1;
 CHECK(wireless_ds4_game_bridge_status(42,(intptr_t)&game,&status)==0 && !status.snapshot_stable);
 unstable=0;
 CHECK(wireless_ds4_game_bridge_status(42,(intptr_t)&game,&status)==0 && status.snapshot_stable);
 return 0;
}

/* Every client can be absent during installation, including the first DS4.
 * Model the game opening the rest after installation. Read back the sample
 * on each handle instead of merely checking the planned assignments. */
static int all_join_orders(void) {
    static const unsigned layouts[3][4]={{0,1,2,3},{2,4,6,7},{0,3,8,12}};
    static const unsigned buttons[]={0x4000,0x80,0x2000,0x1000,0x20};
    unsigned cases=0,reorders=0;
    for(unsigned count=2;count<=4;count++)
    for(unsigned mixed=0;mixed<2;mixed++)
    for(unsigned layout=0;layout<3;layout++)
    for(unsigned stride=0;stride<2;stride++)
    for(unsigned code=0;code<(1u<<(2*count));code++) {
        unsigned order[4],seen=0;
        for(unsigned i=0;i<count;i++) {
            unsigned user=(code>>(2*i))&3;
            seen|=1u<<user;
            order[i]=mixed && user+1==count ? 4 : user;
        }
        if(seen!=(1u<<count)-1)continue;
        for(unsigned mask=0;mask<(1u<<count);mask++) {
            setup(0);
            memset(table_memory,0,sizeof table_memory);
            fixture_stride=stride?0x548:0x5c8;
            native_present=mixed;
            reader_available_mask=((1u<<(count-mixed))-1)&14;
            native=primary;native.buttons=buttons[4];
            tertiary=secondary;tertiary.buttons=buttons[2];
            quaternary=secondary;quaternary.buttons=buttons[3];
            for(unsigned i=0;i<4;i++) {
                g_reader_users[i]=i<count-mixed?(int)(11*(i+1)):-1;
                g_game_reader_slots[i]=-1;
            }
            for(unsigned i=0;i<count;i++) {
                unsigned idx=layouts[layout][i],u=order[i];
                if(u==4)native_no=idx;
                if(mask&(1u<<i))live_client(idx,fixture_stride,11*(u+1),0x05000700+idx,u==4);
            }
            int32_t h=-1,index=-1,handles[4]={-1,-1,-1,-1},users[4];
            uint32_t sony[4]={0},matches[4]={0};
            (void)game_bridge_select_pad_handle(42,table_address-0x20018,1,11,0,-1,&h,&index,handles,sony,matches);
            int endpoint=game_bridge_prepare_client_bindings(11,&h,&index,handles,sony,matches,users);
            CHECK(endpoint>=0 && endpoint<4);
            initialize(h,index,handles,sony,matches);
            full_game.client_binding_magic=POORDS4_CLIENT_BINDING_MAGIC;
            full_game.client_table=(intptr_t)table_memory;
            full_game.client_stride=fixture_stride;
            full_game.client_primary_slot=endpoint;
            game.slots[0].reserved[2]=POORDS4_CLIENT_BINDING_MAGIC;
            game.remote_block_size=sizeof full_game;
            memcpy(full_game.client_users,users,sizeof users);
            g_pad_source.pad_index=0;
            CHECK(selected_primary()==(unsigned)endpoint);
            miss_status=1;
            CHECK(selected_primary()==(unsigned)endpoint && !miss_status);
            miss_status=3;
            CHECK(selected_primary()==POORDS4_MAX_SLOTS && !miss_status);
            for(unsigned i=0;i<count;i++) {
                unsigned idx=layouts[layout][i],u=order[i];
                live_client(idx,fixture_stride,11*(u+1),0x05000700+idx,u==4);
            }
            for(int kind=0;kind<5;kind++) {
                CHECK(!publish_game_pad(&focus,42,(intptr_t)&game,endpoint,&primary,0));
                feed(endpoint);
                for(unsigned i=0;i<count;i++){
                    ScePadData out;
                    CHECK(read(kind,0x05000700+layouts[layout][i],&out)>=0 &&
                          out.connected && out.buttons==buttons[order[i]]);
                }
            }
            cases++;
            if(count==4){
                PoorDS4PadSource source={11,0,0x1100,1};
                g_reader_users[1]=33;g_reader_users[2]=22;
                CHECK(!wireless_ds4_game_bridge_rebind_readers(42,(intptr_t)&game,&source));
                CHECK(selected_primary()==(unsigned)endpoint);
                focus=(GameInputFocus){0};
                CHECK(!publish_game_pad(&focus,42,(intptr_t)&game,endpoint,&primary,0));
                feed(endpoint);
                for(unsigned i=0;i<count;i++){
                    unsigned u=order[i];
                    ScePadData out;
                    CHECK(read(0,0x05000700+layouts[layout][i],&out)>=0 &&
                          out.connected && out.buttons==buttons[u==1?2:u==2?1:u]);
                }
                reorders++;
            }
        }
    }
    printf("join orders=%u secondary reorders=%u\n",cases,reorders);
    CHECK(cases==5280 && reorders==4608);
    return 0;
}

/* A single profile may open both a standard pad and a special accessory.
 * Exercise reversed order, late clients, high rows and native passthrough.
 * Each row has mock ownership and never contacts an external controller. */
static int port_priority_checks(void)
{
    unsigned checks=0, failures=0, bad_select=0, bad_meta=0, bad_pad=0, bad_extra=0, bad_native=0;
    const unsigned buttons[]={0x4000,0x80,0x2000,0x1000,0x20};
    for (unsigned mixed=0;mixed<2;mixed++)
    for (unsigned layout=0;layout<2;layout++)
    for (unsigned ss=0;ss<2;ss++)
    for (unsigned order=0;order<16;order++)
    for (unsigned late=0;late<4;late++)
    for (unsigned rev=0;rev<2;rev++) {
        setup(0);
        const unsigned count=4-mixed;
        fixture_stride=ss?0x548:0x5c8;
        memset(table_memory,0,sizeof table_memory);
        native_no=layout?23:3;native_present=mixed;
        native=primary;native.buttons=buttons[4];
        tertiary=secondary;tertiary.buttons=buttons[2];
        quaternary=secondary;quaternary.buttons=buttons[3];
        reader_available_mask=((1u<<count)-1)&14u;
        int ids[4][2]={0};
        for (unsigned u=0;u<4;u++) {
            g_reader_users[u]=u<count?11*(int)(u+1):-1;
            g_game_reader_slots[u]=-1;
        }
        if (mixed)live_client(native_no,fixture_stride,55,0x05000700+native_no,1);
        for(unsigned phase=0;phase<2;phase++) {
            for (unsigned u=0;u<count;u++)for(unsigned special=0;special<2;special++) {
                unsigned higher=special^((order>>u)&1);
                unsigned row=(layout?2*u+8:u)+higher*(layout?1:4);
                unsigned port=special?2:0,valid=special&&u%2,filter=valid?0xc200046d:0;
                ids[u][special]=0x05000700+row;
                if(!phase && (late&(1u<<special)))continue;
                live_client(row,fixture_stride,11*(u+1),ids[u][special],0);
                uint8_t *p=table_memory+row*fixture_stride;
                memcpy(p+0x28,&port,4);memcpy(p+0x38,&valid,4);memcpy(p+0x3c,&filter,4);
            }
            if(phase)break;
            int32_t h=-1,index=-1,handles[4]={-1,-1,-1,-1},users[4];
            uint32_t sony[4]={0},matches[4]={0};
            (void)game_bridge_select_pad_handle(42,table_address-0x20018,1,11,0,-1,
                                                &h,&index,handles,sony,matches);
            if(!late && h!=ids[0][0])bad_select++;
            int endpoint=game_bridge_prepare_client_bindings(11,&h,&index,handles,sony,matches,users);
            CHECK(endpoint>=0 && endpoint<4);
            initialize(h,index,handles,sony,matches);
            full_game.client_binding_magic=POORDS4_CLIENT_BINDING_MAGIC;
            full_game.client_table=(intptr_t)table_memory;
            full_game.client_stride=fixture_stride;
            full_game.client_primary_slot=endpoint;
            game.slots[0].reserved[2]=POORDS4_CLIENT_BINDING_MAGIC;
            game.remote_block_size=sizeof full_game;
            memcpy(full_game.client_users,users,sizeof users);
            g_pad_source.pad_index=0;
        }
        unsigned endpoint=selected_primary();CHECK(endpoint<4);
        for (int kind=0;kind<5;kind++) {
            primary.timestamp++;
            CHECK(!publish_game_pad(&focus,42,(intptr_t)&game,endpoint,&primary,0));
            feed(endpoint);
            for (unsigned u=0;u<count;u++)for(unsigned i=0;i<2;i++) {
                unsigned special=i^rev;
                int h=ids[u][special];
                unsigned char info[28]={0};
                game_pad_get_controller_info_stub(h,info,&game);
                if (!!info[12]==special)bad_meta++;
                ScePadData out;read(kind,h,&out);
                if (special)bad_extra+=out.connected||out.buttons;
                else bad_pad+=!out.connected||out.buttons!=buttons[u];
                checks++;
            }
            if (mixed) {
                ScePadData out;read(kind,0x05000700+native_no,&out);
                bad_native+=memcmp(&out,&native,sizeof out)!=0;
            }
        }
        CHECK(selected_primary()==endpoint);
    }
    failures=bad_select+bad_meta+bad_pad+bad_extra+bad_native;
    printf("port checks=%u select=%u metadata=%u pad=%u special=%u native=%u\n",
           checks,bad_select,bad_meta,bad_pad,bad_extra,bad_native);
    return failures!=0;
}

#ifdef POORDS4_CONNECTION_NATIVE
/* Independent full-buffer expectations for both information APIs, including
 * passthrough, synthetic metadata and the extended-only error suffix. */
static unsigned char sony_info[48];
static unsigned info_bytes;
static int info_result;
static int mock_info(int handle,void *out){
 (void)handle;
 memcpy(out,sony_info,info_bytes);
 return info_result;
}
static int connection_checks(void){
 const char *other[]={NULL,"","UNKNOWN","PPSA3588","PPSA358890","PPSA35888","ppsa35889","CUSA35889"};
 for(unsigned i=0;i<sizeof other/sizeof *other;i++) CHECK(!game_bridge_connection_policy(other[i]));
 CHECK(game_bridge_connection_policy("PPSA35889")==POORDS4_CONNECTION_NATIVE);
 const unsigned geometry[][2]={{1920,1080},{8192,8192},{1920,942},{0,1080},{1920,0},{8193,1080},{1920,8193}};
 const unsigned types[]={0,1,2,3,255};
 setup(0);
 full_game.connection_policy=POORDS4_CONNECTION_NATIVE;
 game.slots[0].reserved[2]=0;
 CHECK(game_bridge_connection_type(&game,NULL,0)==1);
 game.slots[0].reserved[2]=POORDS4_CLIENT_BINDING_MAGIC;
 full_game.client_binding_magic=0;
 CHECK(game_bridge_connection_type(&game,NULL,0)==1);
 unsigned checks=0;
 for(int policy=0;policy<3;policy++)for(int ext=0;ext<2;ext++)
 for(int role=0;role<4;role++){
  setup(0);
  full_game.connection_policy=policy==2?~POORDS4_CONNECTION_NATIVE:
    game_bridge_connection_policy(policy?"PPSA35889":"PPSA12544");
  game.fp_get_controller_info_trampoline=(intptr_t)mock_info;
  game.fp_get_ext_controller_info_trampoline=(intptr_t)mock_info;
  int h=0x05000700;
  CHECK(!publish_game_pad(&focus,42,(intptr_t)&game,0,&primary,0));
  if(role==1){secondary.count=7;feed(0);h++;}
  if(role==2) live_client(0,0x5c8,11,h,1);
  if(role==3) h+=7;
  info_bytes=ext?48:28;
  for(unsigned g=0;g<sizeof geometry/sizeof *geometry;g++)
  for(unsigned t=0;t<sizeof types/sizeof *types;t++)for(int err=0;err<2;err++){
   unsigned char data[64],expected[64];
   info_result=err?-9:0;
   memset(sony_info,0xaa,sizeof sony_info);
   for(int i=0;i<2;i++){
    sony_info[4+2*i]=geometry[g][i]&255;
    sony_info[5+2*i]=geometry[g][i]>>8;
   }
   sony_info[10]=types[t];
   memset(data,0x5c,sizeof data);
   memcpy(expected,data,sizeof data);
   unsigned char *p=expected+8;
   memcpy(p,sony_info,info_bytes);
   if(role<2){
    int fallback=err||g>=2;
    if(fallback){
     const unsigned char prefix[]={0,0,128,63,128,7,56,4,13,13};
     memcpy(p,prefix,sizeof prefix);
     memset(p+20,0,8);
    }
    p[10]=policy!=1?1:fallback?0:types[t]<=2?types[t]:1;
    p[11]=role?secondary.count:primary.count;
    p[12]=1;memset(p+13,0,7);
    if(err&&ext){p[28]=1;memset(p+29,0,19);}
   }
   int rc=ext?game_pad_get_ext_controller_info_stub(h,data+8,&game):
              game_pad_get_controller_info_stub(h,data+8,&game);
   CHECK(rc==(role<2?0:info_result));
   CHECK(!memcmp(data,expected,sizeof data));
   checks++;
  }
 }
 printf("controller information checks=%u\n",checks);
 return 0;
}
#endif
