/* Circular two-level bootstrap. Derive the effect threshold for each replicate
   analytically using its exposed-day count, with common random numbers. */
#include <stdint.h>
#include <stdlib.h>
#include <math.h>
#define N 10000
typedef struct { double x; int held, cycles; } day;
static inline int sample(uint64_t *state, int n){
    uint64_t z=(*state+=0x9e3779b97f4a7c15ULL);
    z=(z^(z>>30))*0xbf58476d1ce4e5b9ULL;
    z=(z^(z>>27))*0x94d049bb133111ebULL;
    return (int)(((__uint128_t)(z^(z>>31))*n)>>64);
}
static int cmp(const void *a,const void *b){
    double x=*(double*)a,y=*(double*)b;
    return (x>y)-(x<y);
}
static void blocks(day *path,day *cache,int h,int width){
    day s={0};
    for(int i=0;i<width;i++){
        s.x+=path[i].x; s.held+=path[i].held;
    }
    for(int i=0;i<h;i++){
        cache[i]=s;
        s.x+=path[(i+width)%h].x-path[i].x;
        s.held+=path[(i+width)%h].held-path[i].held;
    }
}
void simulate(day *data,int n,int h,int b,double fixed,double delta,
              uint64_t seed,int paths,double *out,int *counts){
    double avg=0,q=0;
    for(int i=0;i<n;i++){avg+=data[i].x; q+=data[i].held;}
    avg/=n; q/=n;
    #pragma omp parallel for schedule(static)
    for(int p=0;p<paths;p++){
        uint64_t rng=seed+0xd1b54a32d192ed03ULL*(p+1);
        day path[730],full[730],tail[730];
        int cycles=0,exposed=0;
        double cut[N],min=INFINITY,max=-INFINITY;
        for(int i=0;i<h;i+=b){
            int j=sample(&rng,n);
            for(int k=0;k<b && i+k<h;k++){
                day d=data[(j+k)%n];
                cycles+=d.cycles; exposed+=d.held;
                path[i+k]=d;
            }
        }
        counts[p]=cycles;
        if(!exposed){out[p]=INFINITY; continue;}
        blocks(path,full,h,b); blocks(path,tail,h,h%b);
        for(int r=0;r<N;r++){
            day s={0};
            if(h%b) s=tail[sample(&rng,h)];
            for(int k=0;k<h/b;k++){
                day d=full[sample(&rng,h)];
                s.x+=d.x; s.held+=d.held;
            }
            double val=s.x+s.held*(delta+fixed/h-avg)/q;
            if(val<min) min=val;
            if(val>max) max=val;
            cut[r]=s.held ? avg-fixed/h+q*(fixed-s.x)/s.held :
                    (s.x>fixed ? -INFINITY : INFINITY);
        }
        qsort(cut,N,sizeof(double),cmp);
        out[p]=(max-min<1e-14) ? INFINITY : cut[N-500];
    }
}
